"""The check before a turn ends: it asks once and then lets go."""
from __future__ import annotations

import ast
import bisect
import errno
import fnmatch
import functools
import heapq
import itertools
import os
import posixpath
import re
import shlex
import stat
import sys
import time
import warnings
from pathlib import Path
from typing import Iterator, NamedTuple

from . import calls, edit_record, session, store, transcript
from . import config as cfg
from .settings import Settings


class _Lazy:
    """A pattern compiled on first use, which then takes the place of its module name: a hook that reads no command never
    pays to compile the reader's patterns."""
    __slots__ = ("pattern", "flags", "name", "real")

    def __init__(self, pattern: str, flags: int = 0):
        self.pattern, self.flags, self.name, self.real = pattern, flags, None, None

    def __getattr__(self, attr: str):
        if attr in _Lazy.__slots__:  # an instance built without __init__, as copy.copy makes one
            raise AttributeError(attr)
        if self.real is None:
            self.real = re.compile(self.pattern, self.flags)
            if self.name and globals().get(self.name) is self:
                globals()[self.name] = self.real
        return getattr(self.real, attr)


# A script named for a check: test_api.py, run_checks.sh, run_checks.ps1, lint.sh, verify.sh. `checkout.sh`, `verify-token.js` and
# `lint_fix.py` are not.
_SCRIPT = _Lazy(r"(?:\S*/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?"
                     r"|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate|runtests)\.(?:py|[cm]?js|ts|rb|sh|ps1|cmd|bat)")
# A script with no extension, which only its exact name and a path tell from an argument: `bin/test`, `./run_tests`. The system's own
# `/bin/test` is the shell's `[`.
_BARE_SCRIPT = _Lazy(r"(?!-|\w*=|/(?:usr/(?:local/)?)?bin/test$)\S*/(?:tests?|lint|check|run[_-]?tests)")
# A tool's own file, as in `node node_modules/jest/bin/jest.js`.
_MODULE_FILE = _Lazy(r"(?:\S*/)?node_modules/([\w.-]+)/bin/\1\.js")
# A task named for setting up, cleaning, fixing or watching checks nothing: `lint:fix`, `test-setup`, `test:watch`.
# `format` alone is one of those, but a task that starts with `check` and names it, `check-format`, runs `prettier --check`.
_TASK = _Lazy(r"(?![\w:.-]*[:_-](?:fix|data|setup|clean|seed|env|db|reset|fixtures|install|server|watch|updates|gen"
                   r"|bundle|autofix|fixall|write|staged)(?![^\W_]))"
                   r"(?!(?!check[:_-])[\w:.-]*[:_-]format(?![^\W_]))"
                   r"(?:tests?|lint|type-?check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer"
                   r"|detekt)(?:[:_-][\w:.-]*)?")
# A test suite's task, by its exact name, in the tools whose tasks a project names itself.
_SUITE = _Lazy(r"(?:unit|e2e)(?:[_:-]tests?)?|integration[_:-]tests?")
# Gradle's task names that run a check: `testDebugUnitTest`, `lintDebug`, `integrationTest`, `allTests`, `ktlintCheck`. The Android and
# Java plugins name the tasks that only build, install or clean a test after it as well.
_GRADLE_CHECK = _Lazy(r"(?!(?:clean|compile|process|assemble|bundle|install|uninstall|package|pre|prepare|generate|validateSigning|publish"
                      r"|merge|create|copy|build|write|extract|link|kapt|ksp|transform|collect|map|desugar|strip|sync|download|update|delete"
                      r"|remove|setup|reset|seed|configure|init|start|stop|deploy|skip|list|print|watch|open)(?![a-z]))"
                      r"(?!\w*(?:Classes|Jar|Resources|Fixtures|Fix|Baseline|Watch|Compile|SigningConfig|Dex|DataBinding)(?![a-z]))"
                      r"(?:(?:test|lint)(?![a-z])\w*|\w*(?:Tests?|Check))")
_SBT_CHECK = _Lazy(r"(?:[\w.-]+[/:]){0,4}test(?:Only|Quick)?(?:\s.*)?", re.S)  # one word, which holds the task's own arguments when quoted
_RUNNERS = {"pytest", "py.test", "unittest", "tox", "nox", "jest", "vitest", "mocha", "rspec", "phpunit", "ctest",
            "tsc", "mypy", "pyright", "ruff", "eslint", "flake8", "pylint", "clippy", "golangci-lint", "rubocop",
            "basedpyright", "bandit", "behave", "ava", "jasmine", "oxlint", "stylelint", "vue-tsc", "svelte-check",
            "staticcheck", "gotestsum", "ginkgo", "govulncheck", "standardrb", "brakeman", "cucumber", "phpstan",
            "psalm", "phpcs", "pest", "ktlint", "detekt", "clang-tidy", "cppcheck", "swiftlint", "hlint", "shellcheck",
            "bats", "tflint", "hadolint", "actionlint", "yamllint", "markdownlint", "markdownlint-cli2"}
# The subcommands that check: `playwright install`, `cypress open`, `pre-commit install` and `biome format` don't.
_SUBCOMMAND = {"playwright": ("test",), "cypress": ("run",), "pre-commit": ("run",), "biome": ("check", "lint", "ci"),
               "ty": ("check",), "srb": ("tc", "typecheck"), "pyre": ("check",), "ng": ("test", "lint", "e2e"),
               "dbt": ("test",), "dune": ("test", "runtest"), "gleam": ("test", "check"), "lein": ("test", "check")}
# Subcommands of a check tool that check nothing, and the tool's own flags before them that take a value.
_NOT_CHECKS = {"ruff": ({"clean", "rule", "linter", "config", "version", "server", "analyze", "help",
                         "generate-shell-completion"}, {"--config"}),
               "tox": ({"list", "l", "config", "c", "quickstart", "q", "depends", "de", "devenv", "d"},
                       {"-c", "--conf", "--root", "--workdir", "-x", "--override", "-e"})}
# Flags that list, print or only install instead of running, for tools where the same flag elsewhere runs: `tox -lv`, `go test -c`.
_ONLY_LISTS = {"tox": r"-[vqr]*[la]\w*|--notest", "nox": r"-[vrR]*l\w*", "ctest": r"-V*N\w*", "go": r"--?(?:n|c|run[= ]\^\$)",
               "jest": "-v", "eslint": "-v", "pytest": "-V", "py.test": "-V", "composer": r"-l|--list",
               "task": r"-(?=[a-zA-Z]*[nlaih])[a-zA-Z]+|--(?:dry|summary|status|list|list-all|json|init|help|version)",
               "mage": r"-(?:l|h|init|clean|version)",
               "cargo": r"nextest (?:list|archive|show-config)\b.*", "vitest": r"list",
               "rake": r"-[nPTWD]|--dry-run|--prereqs|--tasks|--where|--describe",
               "just": r"-[nls]|--dry-run|--list|--summary|--show|--evaluate|--dump|--variables",
               "ninja": r"-n|-t", "mvn": r"-D(?:skipTests|maven\.test\.skip(?:\.exec)?)(?:=true)?|test-compile",
               "mvnw": r"-D(?:skipTests|maven\.test\.skip(?:\.exec)?)(?:=true)?|test-compile",
               **dict.fromkeys(("gradle", "gradlew"), r"-m|--dry-run")}
_FORMATTERS = {"black", "prettier", "isort", "rustfmt", "cargo fmt", "ruff format", "terraform fmt", "dotnet format",
               "mix format", "deno fmt", "gleam format"}
_FORMAT_CHECKS = {"--check", "-check", "--check-only", "--check-formatted", "--verify-no-changes"}
_TASK_FIRST = {"cargo", "go", "dotnet", "swift", "mix", "deno", "bazel", "bazelisk", "flutter", "dart", "rails",
               "manage.py", "artisan", "hatch", "stack", "cabal", "meson", "terraform", "task", "mage"}  # the first argument names the task
_TASK_ANY = {"make", "gmake", "just", "mvn", "mvnw", "gradle", "gradlew", "rake", "sbt", "zig", "turbo", "nx", "lerna",
             "xcodebuild", "ninja"}
_PACKAGE_MANAGERS = {"npm", "pnpm", "yarn", "bun"}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
_WINDOWS_SHELLS = {"cmd", "powershell", "pwsh"}
# The flags that take a value, for tools whose task follows; any other is a switch (`-w`: npm's workspace, pnpm's root).
_VALUE_FLAGS = {
    **dict.fromkeys(("make", "gmake"), {"-C", "-f", "-I", "-o", "-W", "--directory", "--file", "--makefile",
                                        "--include-dir", "--old-file", "--assume-old", "--what-if", "--new-file",
                                        "--assume-new"}),
    **dict.fromkeys(("gradle", "gradlew"), {"-x", "--exclude-task", "--tests", "--task", "-p", "--project-dir", "-b", "--build-file",
                                            "-c", "--settings-file", "-g", "--gradle-user-home", "-I", "--init-script",
                                            "--include-build", "--console", "--max-workers", "--warning-mode", "--project-cache-dir",
                                            "--configuration", "--dependency"}),
    "just": {"-f", "--justfile", "-d", "--working-directory"},
    "cargo": {"-C", "--config", "-Z", "--color", "--manifest-path"},
    "go": {"-C"},
    "task": {"-d", "--dir", "-t", "--taskfile", "-o", "--output", "-C", "--concurrency", "-I", "--interval", "--sort"},
    "mage": {"-d", "-w", "-t", "-compile", "-gocmd", "-goos", "-goarch", "-ldflags"},
    "composer": {"-d", "--working-dir"},
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},  # `stdbuf -o0 FOO=1 pytest` runs `FOO=1`
    "xargs": {"-a", "-d", "-E", "-I", "-L", "-n", "-P", "-s", "-J", "-R", "-S", "--arg-file", "--delimiter", "--max-args",
              "--max-procs", "--max-chars", "--max-lines", "--process-slot-var"},
    "env": {"-u"},
    "lein": set(),  # `lein -o test`: every flag before the task is a switch
    "dbt": {"--profiles-dir", "--project-dir", "--log-path", "--log-level", "--log-format", "--target-path"},
    "npm": {"-w", "--workspace", "-C", "--prefix", "-c", "--call", "--package", "--script-shell", "--loglevel"},
    "pnpm": {"-F", "--filter", "--filter-prod", "-C", "--dir", "--workspace-concurrency", "--resume-from", "--package",
             "--reporter", "--loglevel", "--env-file"},
    "yarn": {"--cwd", "--require", "-p", "--package"},
    "bun": {"-F", "--filter", "--cwd", "--env-file", "--shell", "--elide-lines", "-c", "--config", "-r", "--preload",
            "--require", "--import", "-p", "--package"},
}
# The runners that fetch a package and run it take the flags of the manager they come from.
_VALUE_FLAGS |= {"npx": _VALUE_FLAGS["npm"] | {"-p", "--shell", "--cache", "--userconfig", "--registry"},
                 "pnpx": _VALUE_FLAGS["pnpm"], "bunx": _VALUE_FLAGS["bun"]}
# pwsh's flags that take a value, and the ones after which no command line follows, by their documented names.
_POWERSHELL_VALUES = {"executionpolicy", "ex", "ep", "inputformat", "inp", "if", "outputformat", "o", "of", "windowstyle",
                      "w", "workingdirectory", "wd", "wo", "configurationname", "config", "configurationfile",
                      "custompipename", "settingsfile", "settings", "psconsolefile"}
_POWERSHELL_STOPS = {"ec", "cwa", "commandwithargs", "ea", "encodedarguments", "v", "version", "h", "help", "?"}
# The short flag that takes inline code, last in a cluster as in `ruby -pe`, and its long forms.
_INLINE = {"python": ("c", ()), "node": ("ep", ("--eval", "--print")), "ruby": ("e", ()), "php": ("r", ())}
_ONLY_PRINTS = {"--version", "--help", "-h", "--collect-only", "--co", "--list", "--listTests", "--list-tests",
                "--no-run", "--setup-only", "--listFilesOnly", "--list-suites", "--list-test-files",
                "--fixtures", "--markers", "--showConfig", "--init", "--install-types", "--auto-gen-config",
                "--dry-run", "--just-print", "--recon", "-list", "--clearCache", "--clear-cache", "--list-msgs",
                "--list-msgs-enabled", "--print-config", "--setup-plan", "--show-only", "--listenvs", "--listenvs-all",
                "--list-sessions", "-show-only", "-print-labels", "--print-labels", "-help", "--list-presets",
                "--show-settings", "--show-files", "--showconfig", "--list-groups", "--list-conf-levels",
                "--list-extensions", "--generate-rcfile", "--generate-toml-config", "--help-msg", "--full-documentation",
                "--long-help", "--env-info", "--collectonly", "--fixtures-per-test"}
# Each wrapper's own arguments before the command it runs: a container or service, a time limit.
_WRAPPERS = {**dict.fromkeys(("sudo", "env", "time", "nice", "nohup", "stdbuf", "xargs", "npx", "pnpx", "bunx",
                              "uvx", "nyc", "c8", "if", "then", "else", "elif", "do", "while", "until", "!", "{",
                              "command", "exec", "eval", "watch", "xvfb-run", "cross-env", "caffeinate", "unbuffer",
                              "chronic", "ionice", "arch", "elixir -S", "devbox run", "mise run", "poe", "deno task",
                              "uv run", "uv tool run", "pipx run", "poetry run", "pipenv run", "pdm run", "hatch run",
                              "rye run", "conda run", "mamba run", "pixi run", "bundle exec", "rbenv exec",
                              "asdf exec"), 0),
             "function": 1,
             **dict.fromkeys(("timeout", "gtimeout", "rvm", "nvm exec", "mise exec", "mise x", "docker exec", "docker run",
                              "docker compose run", "docker compose exec", "docker-compose run", "docker-compose exec",
                              "podman exec", "podman run", "kubectl exec", "direnv exec", "nix develop", "nix shell",
                              "flock", "script"), 1),
             **dict.fromkeys(("command -v", "command -V"), None)}  # these only say where a command is
_TASK_RUNNERS = {"hatch run", "pdm run", "mise run", "devbox run", "poe", "deno task"}  # wrappers that run a task the project names too
_NX_TARGETS = {"-t", "--target", "--targets"}
# A container tool's own flags before its subcommand: those that take a value, then the switches. Any other, such as compose's
# `--dry-run` or docker's `--version`, may run nothing.
_COMPOSE_FLAGS = ({"-f", "--file", "-p", "--project-name", "--profile", "--env-file", "--project-directory", "--parallel",
                   "--progress", "--ansi"}, {"--all-resources", "--compatibility", "--verbose"})
_DOCKER_FLAGS = ({"-c", "--context", "-H", "--host", "-l", "--log-level", "--config", "--tlscacert", "--tlscert", "--tlskey"},
                 {"-D", "--debug", "--tls", "--tlsverify"})
_OWN_FLAGS = {
    "docker": _DOCKER_FLAGS, "docker compose": _COMPOSE_FLAGS,
    "docker-compose": (_COMPOSE_FLAGS[0] | _DOCKER_FLAGS[0], _COMPOSE_FLAGS[1] | _DOCKER_FLAGS[1] | {"--no-ansi", "--skip-hostname-check"}),
    "podman": ({"-c", "--connection", "--url", "--identity", "--log-level", "--root", "--runroot", "--runtime", "--runtime-flag",
                "--storage-driver", "--storage-opt", "--tmpdir", "--cgroup-manager", "--events-backend", "--network-cmd-path",
                "--conmon", "--module", "--ssh", "--volumepath", "--imagestore", "--hooks-dir"},
               {"-r", "--remote", "--syslog", "--transient-store"}),
    "kubectl": ({"-n", "--namespace", "--context", "--cluster", "--user", "--kubeconfig", "-s", "--server", "--token", "--as",
                 "--as-group", "--as-uid", "--cache-dir", "--certificate-authority", "--client-certificate", "--client-key",
                 "--request-timeout", "--tls-server-name", "--username", "--password", "-v", "--v", "--vmodule"},
                {"--insecure-skip-tls-verify", "--match-server-version", "--warnings-as-errors", "--disable-compression"}),
}
# Wrappers that read `x=1` before the command as an assignment; the others run a command named `x=1`, which fails.
# The shell's own words take `a[1]=1` too, where zsh reads it after `env` as a pattern that matches no file.
_TAKE_ASSIGNS = frozenset({"sudo", "env", "cross-env", "watch"})
_SHELL_ASSIGNS = frozenset({"time", "eval", "if", "then", "else", "elif", "do", "while", "until", "!", "{", "function"})
# The flag whose value is a whole command line, read as `sh -c` reads one.
_LINE_FLAGS = {"nix-shell": ("--run", "--command")}
_COMMANDS = (_RUNNERS | set(_SUBCOMMAND) | _TASK_FIRST | _TASK_ANY | _PACKAGE_MANAGERS | _SHELLS | set(_INLINE)
             | set(_WINDOWS_SHELLS)
             | set(_LINE_FLAGS) | {key.split()[0] for key in (*_WRAPPERS, *_FORMATTERS)} | {"coverage", "composer"})
_PYTHON = _Lazy(r"py(?:thon[\d.]*)?")  # `py` is the Windows launcher
_VARIABLE = _Lazy(r"\$\{?\w+\}?")  # "$PY -m pytest": a variable that holds the interpreter
_ASSIGN = re.compile(r"[A-Za-z_]\w*(?:\[[1-9]\d*\])?\+?=")  # zsh fails on `a[0]=1 cmd` and `a[x]=1 cmd`
_EVAL_ASSIGN = _Lazy(r"[A-Za-z_]\w*\+?=")  # zsh gives `eval` the word `a[1]=1` as a pattern that matches no file
_PLAIN_ASSIGN = _Lazy(r"[^\s=\[\]*?]+=")  # `env` sets any `name=value`; zsh fails on a pattern that matches no file
_ARRAY_NAME = _Lazy(r"[A-Za-z_]\w*(?:\[[^\]]*\])?\+?=")
_HEREDOC = _Lazy(r"""(?<!<)<<(?!<)(-?)[ \t]*((?:[^\s'"\\<>|&;()]|\\.|'[^']*'|"(?:[^"\\]|\\.)*")+)""")
_TAG_QUOTE = _Lazy(r"""'([^']*)'|"((?:[^"\\]|\\.)*)"|\\(.)""")  # a heredoc tag's quotes and backslashes, which bash drops
# A pipe with no command after it, or a `<` with a pipe for its file, is a syntax error, so nothing in the command runs.
# The look back comes after the `|` or `<`, so a search skips straight to one.
_EMPTY_PIPE = _Lazy(r"\|(?<![\\|]\|)(?:&|(?![&|]))\s*(?:[|&;)]|!(?!\S)|$)|<(?<![<\\]<)\s*\|")
_BASH_ESCAPE = _Lazy(r"\\([\\$`\n])|\$[({]|`")  # what bash rewrites in an unquoted heredoc's body
_SEPARATORS = frozenset(";&|()`\n")
_FD_DUP = _Lazy(r"(?<![^\s;&|()])(\d*)([<>])&(?:\d+|-)(?![^\s;&|()<>])")  # `2>&1`, `>&2`, `<&3`, `3>&-`
_FD_FILE = _Lazy(r"""(?<![^\s;&|()])(?:&(?=>)|(?:[02-9]|\d\d+)>>?[ \t]*(?:"[^"\n]*"|'[^'\n]*'|[^\s'"<>|&;()]+))""")
_PLAIN = _Lazy(r"(?:[^\\'\"`$(#]|\$(?!\()|(?<=[^ \t\n;&|()])#)+")
_PLAIN_GROUPED = _Lazy(r"(?:[^\\'\"`$()#]|\$(?!\()|(?<=[^ \t\n;&|()])#)+")  # inside `(` or `$(`, where `)` closes
_PLAIN_QUOTED = _Lazy(r"[^\\\"$`]+")  # inside double quotes
# An input redirect, with the descriptor it names when a number or a `{name}` stands alone before it; `{fd}<&-` fails
# with no `$fd`, so it reads as one of 0. `<<<`, `<<` and `<>` go with their descriptor.
_INPUT_REDIRECT = _Lazy(r"(?:(?<!\S)(\d+|\{[A-Za-z_]\w*\}(?!<&-)))?<(?:<<?|>)?(?!\()")
# What may follow cat's heredoc: its `-`, the end of a `( ... )` or `{ ...; }` it is alone in, a pipe or `|&`, then `tee`s.
_CAT_PIPE = _Lazy(r"[ \t]*(?:-[ \t]*)?(?:(\)|;[ \t]*[)}])[ \t]*)?\|(?:&|(?!\|))"
                       r"((?:[ \t]*tee(?:[ \t]+[^\s;&|<>()`$'\"\\]+)*[ \t]*\|(?:&|(?!\|)))*)")
# `f()` or `function f`: a function definition, whose body runs only when called.
_DEFINES = _Lazy(r"(?:^|[\s;&|(){}])[^\s;&|()<>=$`{}]+[ \t]*\([ \t]*\)|(?:^|[;&|(){}])[ \t]*function[ \t]+[^\s;&|()<>]")
_CODE_LIMIT = 32_000  # characters of Python code read for a check; longer code asks for one
_code_left = _CODE_LIMIT  # what is left of it in one `is_check` call, over all the code its command line holds
_CHECKED = "\0"  # the code a heredoc's code that is a check reads as, so it is not parsed or counted twice
# A message's tool_use rows are stamped before its Edit's PostToolUse records the edit.
_SAME_MESSAGE_SLACK = 5
_RUN_BUDGET = 100000  # path names one hook run may have resolved, over all the commands it reads
_run_left: int | None = None  # what is left of it while a hook runs; None outside one, where only a command's own budget counts
# A symlink to a deep folder costs more to resolve than the names counted, so the run also stops resolving at a time.
_RUN_SECONDS = 2.0
_run_until = 0.0
_reported = False  # whether this hook run has printed a reader error


class _TimeUp(Exception):
    """The hook run's time or budget ran out while a command was being split."""


def _charge(names: int) -> bool:
    """Takes `names` off the hook run's budget. False once it is spent or its time is up."""
    global _run_left
    if _run_left is None:
        return True
    _run_left -= names
    return _run_left >= 0 and time.monotonic() <= _run_until


def _one_run(hook):
    """`hook` with one path budget and one deadline for everything it reads."""
    @functools.wraps(hook)
    def run(*args, **kwargs):
        global _run_left, _run_until, _reported
        _run_left, _run_until, _reported = _RUN_BUDGET, time.monotonic() + _RUN_SECONDS, False
        try:
            return hook(*args, **kwargs)
        finally:
            _run_left = None
    return run


def _or_else(answer):
    """The reader, answering the safe `answer` for a command it fails to read, so the gate asks rather than says nothing;
    an `answer` that is a function is called with the reader's arguments."""
    def wrap(read):
        @functools.wraps(read)
        def safe(*args, **kwargs):
            try:
                return read(*args, **kwargs)
            except _TimeUp:
                return answer(*args, **kwargs) if callable(answer) else answer
            except Exception as exc:
                _report(exc)
                return answer(*args, **kwargs) if callable(answer) else answer
        return safe
    return wrap


def _report(exc: Exception) -> None:
    """One stderr line with the error's type and its innermost place in the plugin. Its text and the command are left
    out, since either can carry a repository's."""
    global _reported
    if _reported and _run_left is not None:  # one line per hook run; outside one, each error prints
        return
    _reported = True
    import traceback
    here = os.path.dirname(os.path.abspath(__file__))
    frame, line = [(frame, line) for frame, line in traceback.walk_tb(exc.__traceback__)
                   if os.path.dirname(os.path.abspath(frame.f_code.co_filename)) == here][-1]
    try:
        print(f"model-router: {type(exc).__name__} at {os.path.basename(frame.f_code.co_filename)}:{line}; "
              "the safe answer stands", file=sys.stderr)
    except (OSError, ValueError):  # stderr closed or broken: the safe answer still goes back
        pass


def note_edit(hook_input: dict) -> None:
    tool_input = cfg.tool_input(hook_input)
    path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    if not path or not _in_project(hook_input, path):
        return
    by_agent = bool(hook_input.get("agent_id"))
    try:
        written = (cfg.project_dir(hook_input) / _own_home(path)).stat()
        wrote = [[round(written.st_mtime, 3), written.st_size]]
    except (OSError, RuntimeError, ValueError):
        wrote = []
    edit_record.note_tool_edit(hook_input.get("session_id"), by_agent, wrote)


def _native(path: str, windows: bool = os.name == "nt") -> str:
    """Git Bash's `/c/Users/me` as the `c:/Users/me` Windows reads. Elsewhere, the path as it is; PowerShell reads it as a
    folder at the current drive's root, so its paths don't come here."""
    return re.sub(r"^/([A-Za-z])(?:/|$)", r"\1:/", path) if windows else path


def _own_home(path: str) -> str:
    r"""`~`, `~/path` and `~\path` as the user's home. A `~name` stays as written, since ntpath guesses a folder for any
    name."""
    return os.path.expanduser(path) if path == "~" or path.startswith(("~/", "~\\")) else path


def _in_project(hook_input: dict, path: str) -> bool:
    """Whether `path` is under the hook's cwd or the session's starting project root, since cwd can move into a
    subfolder; --add-dir directories aren't in hook input, so files there count only while cwd is inside one."""
    if "\0" in path:  # Python 3.13 on Windows resolves it no further, so it can't be compared with the project
        return True
    cwd = cfg.project_dir(hook_input)
    roots = [cwd, *([Path(os.environ["CLAUDE_PROJECT_DIR"])] if os.environ.get("CLAUDE_PROJECT_DIR") else [])]
    try:
        target = _real(str(cwd / _own_home(path)))
        return target is None or any(Path(target).is_relative_to(root.resolve()) for root in roots)
    except (OSError, RuntimeError, ValueError):
        return True


def _unscanned(hook_input: dict, *_, **__) -> None:
    """What a failed look at an agent's shell work answers: it wrote a project file just now, so the Stop check asks."""
    edit_record.note_shell_edit(hook_input.get("session_id"), store.now())


@_one_run
@_or_else(_unscanned)
def agent_finished(hook_input: dict, tail: str | None = None) -> str | None:
    """The note kept for the main conversation about what a subagent's shell changed, if this stop made one; its commands
    are in its own transcript, whose end is `tail` when the caller has read it."""
    shell = _shell(hook_input, tail)
    wrote = _note_work(hook_input, shell)
    # A report handed back was noted at the hand-back itself, before the prompt that carries it.
    handed = any(block.get("name") == "SubagentHandback"
                 for _, block in transcript.rows(shell.tail).tool_uses('"SubagentHandback"'))
    note = None if handed else _unnamed(hook_input, shell)
    if note:  # an agent that is sent a message stops again, and that stop scans nothing new
        _keep_scan(hook_input, shell, wrote)
    return note


def _note_work(hook_input: dict, shell: _Shell) -> float:
    """Counts what the agent's shell changed as an edit and what it checked as checked; returns when its shell last
    changed a file no check covers, else 0."""
    session_id = hook_input.get("session_id")
    wrote = _wrote_unchecked(hook_input, shell)
    if wrote:
        edit_record.note_shell_edit(session_id, wrote)
        return wrote
    record = edit_record.load(session_id)
    if not record.unchecked():
        return 0.0
    edited = record.edited_at
    # A reviewer's read counts when it follows a message from the main conversation no earlier than 5 s before the edit.
    if (_check_started_in(hook_input, shell.tail or "", edited, shell.read) or _reviews(hook_input.get("agent_type"))
            and _read_since(shell.tail, _told_at(shell.tail, edited - _SAME_MESSAGE_SLACK, shell.started))):
        edit_record.note_checked_up_to(session_id, edited)
    return 0.0


_TAIL = 4 * 1024 * 1024  # a check early in a long turn sits this far back and still counts


class _Shell(NamedTuple):
    """What an agent's shell did, read from its transcript and from the disk."""
    tail: str | None
    ran: dict  # when each shell call started and ended, by call. One left in the background runs until now.
    checks: list  # the calls that ran a check
    heredoc: float  # when a heredoc the transcript shows last wrote a project file
    changed: list  # (time, path, size) of each project file changed since the agent started
    whole: bool  # the tail holds the whole transcript, so a call's place in `ran` is its number
    started: float  # when the transcript begins
    unseen: float  # a change before this is from the part of a long transcript that wasn't read. 0 when all was.
    covers: float  # when the latest shell call this scan covers started, or 0 when a later hook must scan again
    found: float | None  # what an earlier hook's scan of these same calls found, when this hook made none
    read: dict | None = None  # whether each call this hook read is a check, by call


def _keep_scan(hook_input: dict, shell: _Shell, wrote: float) -> None:
    """Keeps what this hook's scan found for the agent's next hook, which then acts on it without a scan of its own."""
    if shell.covers:
        edit_record.keep_scan(hook_input.get("session_id"), hook_input.get("agent_id"), shell.covers, wrote)


# `serve &` and `(serve &)`, not `a && b`, `2>&1`, `&>log` or `|&`.
_DETACHED = _Lazy(r"(?<![&>|<\\])&(?=\s|\)|$)")
# In PowerShell an `&` that opens a statement runs the command after it, and only one after a command is a job.
# So is a `Start-Job` or a `Start-Process` with no `-Wait`, as a statement or as what a variable is set to.
_DETACHED_POWERSHELL = _Lazy(r"[^\s;|({=&><][ \t]*&(?=\s|\)|$)"
                                  r"|(?:^|[;|({&=])[ \t]*(?:start-job|sajb|start-threadjob"
                                  # Only an `Invoke-Command` with `-AsJob` is a job; `_without_idle_invoke_command` blanks the rest.
                                  r"|invoke-command|icm"
                                  # A bare `start` with no command after it is a hashtable key or a switch label.
                                  r"|(?:start-process|saps|start(?=[ \t]+[^\s={]))"
                                  # A `-Wait` more than 300 away reads as no wait: a job too many, never one too few.
                                  r"(?!(?:[^;|&\n`]|`[ \t]*\n|`){0,300}\s-wait\b(?!:[ \t]*\$false)))(?![\w-])",
                                  re.IGNORECASE | re.MULTILINE)
# A statement runs to a `;`, `|`, `&` or line break, and a backtick before a line break joins the next line.
_ASJOB = _Lazy(r"\s-asjob\b(?!:[ \t]*\$false)", re.IGNORECASE)
_STATEMENT_RUN = _Lazy(r"(?:[^;|&\n`]|`[ \t]*\n|`)+")
_INVOKE_COMMAND = _Lazy(r"((?:^|[;|({&=])[ \t]*)(invoke-command|icm)(?![\w-])", re.IGNORECASE | re.MULTILINE)
# A command that ends a job it started: `kill %1`, `kill $PID`, `wait $PID`. A `wait` alone ends them all.
_REAPS = _Lazy(r"(?<![^;&|({\n])[ \t]*(?:(?:then|do|else)[ \t]+)?(wait|p?kill)(?![\w.-])[ \t]*([^;&|)\n]*)")
# `$p.WaitForExit()` waits for the process `$p` holds; with a timeout it may return with the process still running.
_REAPS_POWERSHELL = _Lazy(r"(?:(?<![^;&|({=\n])[ \t]*|(?<=[\w)\]])\.(?=waitforexit\(\s*\)))"
                               r"(wait-job|wjb|(?:stop|wait)-process|spps|stop-job|spjb|p?kill|waitforexit"
                               r"|(?:receive-job|rcjb)(?=[^;&|)\n]{0,300}\s-wait\b))"
                               r"(?![\w-])[ \t]*([^;&|)\n]*)", re.IGNORECASE)


def _without_idle_invoke_command(text: str) -> str:
    """The text with each `Invoke-Command` that has no `-AsJob` after it in its statement blanked to `x`s, done once per
    statement since a lookahead from every command name is quadratic."""
    asjobs = [found.start() for found in _ASJOB.finditer(text)]
    ends = [found.end() for found in _STATEMENT_RUN.finditer(text)]

    def blank(found: re.Match) -> str:
        after = bisect.bisect_left(asjobs, found.end(2))
        started = after < len(asjobs) and asjobs[after] <= ends[bisect.bisect_left(ends, found.end(2))]
        return found.group() if started else found.group(1) + "x" * len(found.group(2))
    return _INVOKE_COMMAND.sub(blank, text)


@_or_else(True)
def _detaches(command: str, powershell: bool = False) -> bool:
    """Whether the command leaves something running behind it: an `&` outside quotes, arithmetic and text fed to
    a program, for a job the command doesn't end itself."""
    bare = _bare(_without_here_strings(command) if powershell else _without_heredocs(command), powershell)
    jobs = list(_DETACHED_POWERSHELL.finditer(_without_idle_invoke_command(bare)) if powershell
                else _DETACHED.finditer(bare))
    reaps = _REAPS_POWERSHELL if powershell else _REAPS
    if not jobs or any(name.lower() in ("wait", "wait-job", "wjb") and not rest.strip()
                       for name, rest in reaps.findall(bare, jobs[-1].end())):
        return False
    # In PowerShell `Wait-Job $a,$b` ends two jobs, unless `-Any` comes back at the first.
    return len(jobs) > sum(1 + (powershell and "-any" not in rest.lower()) * rest.count(",")
                           for _, rest in reaps.findall(bare, jobs[0].end()))


def _bare(command: str, powershell: bool = False, nested: bool = True) -> str:
    """The command with its quoted text and arithmetic taken out; a `$(...)` inside double quotes is a command again, and
    in PowerShell a bare `((` is two groups. Without `nested`, the text of a `$(...)`, `(...)` or backticks goes too."""
    out, inside, i, escaped = [], [], 0, -1  # `inside` holds each quote, `$(` and `(` still open
    # A `#` inside `${...}` is no comment: the nearest of `${` and `}` before it tells whether one is open.
    braces = [(m.start(), m.group() == "${") for m in re.finditer(r"\$\{|\}", command)] if "#" in command else []
    while i < len(command):
        top = inside[-1] if inside else ""
        if top in ("'", "`"):  # quoted text goes whole, up to its closing quote
            end = command.find(top, i)
            if end < 0:
                break
            inside.pop()
            i = end + 1
            continue
        keep = nested or not inside
        if plain := (_PLAIN_QUOTED if top == '"' else _PLAIN_GROUPED if top else _PLAIN).match(command, i):
            if keep and top != '"':  # a run of text no branch below reads
                out.append(plain.group())
            i = plain.end()
            continue
        char = command[i]
        if char == "\\" or (char == "`" and powershell):
            if keep:
                out.append("" if top == '"' else command[i:i + 2])
            escaped, i = i + 2, i + 1
        elif (char == "#" and top != '"' and i != escaped and (not i or command[i - 1] in " \t\n;&|()")
              and (not (at := bisect.bisect_left(braces, (i,))) or not braces[at - 1][1])):
            end = command.find("\n", i)
            i = len(command) if end < 0 else end
            continue
        elif command.startswith("$((", i) or top != '"' and not powershell and command.startswith("((", i):
            close = command.find("))", i)
            i = len(command) if close < 0 else close + 1
        elif command.startswith("$(", i):
            inside.append("$(")
            i += 1
        elif top == '"':
            if char == '"':
                inside.pop()
        elif char in "'\"" or char == "`" and not nested:
            inside.append(char)
            if not nested:  # quoted text glues to a digit after it: `'a'3<in` is the word a3, then `<in`
                out.append("_")
        elif char == "(":
            inside.append(char)
            if keep:
                out.append(char)
        elif char == ")" and top in ("$(", "("):
            inside.pop()
            if keep:
                out.append(char)
        elif keep:
            out.append(char)
        i += 1
    return "".join(out)
# A FAT or network folder keeps a change time to a second or two, rounded down, so a file a short command wrote
# can read as changed just before the command started.
_COARSE = 2.0


def _shell(hook_input: dict, tail: str | None = None) -> _Shell:
    transcript_path = hook_input.get("agent_transcript_path")
    tail = session.transcript_tail(transcript_path, _TAIL) if tail is None else tail
    try:
        whole = os.path.getsize(os.path.expanduser(str(transcript_path or ""))) <= _TAIL
    except (OSError, ValueError):
        whole = False
    heredoc, unsure, calls, read, background, commands = 0.0, 0.0, {}, {}, set(), []
    for stamp, block in _stamped(tail, '"command"'):
        given = block.get("input") if isinstance(block.get("input"), dict) else {}
        command = given.get("command")
        if not isinstance(command, str) or not command.strip():
            continue
        call = block["id"] if isinstance(block.get("id"), str) else f"#{len(calls)}"
        calls[call] = stamp
        commands.append((stamp, call, block, given, command))
    # Checks are read first and newest first, as the main conversation's are, before the reads below spend the budget.
    for _, call, block, _, command in reversed(commands):
        if not _charge(0):
            break
        if isinstance(block.get("id"), str) and call not in read:  # a repeated id keeps its newest row's reading
            read[call] = _project_check(hook_input, command, block.get("name") == "PowerShell")
    moved = transcript.rows(tail).moved({call for _, call, *_ in commands})
    for stamp, call, block, given, command in commands:
        if not read.get(call) and (given.get("run_in_background") is True or call in moved
                                   or _detaches(command, block.get("name") == "PowerShell")):
            background.add(call)
        writes = _heredoc_writes(hook_input, command, block.get("name") == "PowerShell")
        # A file that changed while a check ran is taken for that check's output, so the disk can't tell of this one.
        heredoc = max(heredoc, stamp if writes or writes is None and read.get(call) else 0.0)
        unsure = max(unsure, stamp if writes is None else 0.0)
    started, now, finished = _started(transcript_path), store.now(), transcript.rows(tail).notified(background)
    ran = {call: (start, finished.get(call) or (now if call in background else end))
           for call, (start, end) in zip(calls, _ran_until(tail, calls))}
    background -= set(finished)
    # An agent can meet two or three hooks: a hand-back, a stop, a stop again after a message. One scan covers its
    # shell calls until it runs another, unless one runs in the background and can still change a file.
    agent, latest = hook_input.get("agent_id"), round(max(calls.values(), default=0.0), 3)
    found = None if background else edit_record.load(hook_input.get("session_id")).scan_found(agent, latest)
    scan = bool(calls and started and found is None)
    checks, cut = [call for call in calls if read.get(call)], []
    changed = _changed_on_disk(hook_input, started, cut) if scan else []
    if unsure and (cut or not scan):  # a whole scan shows whether that file is in the project
        heredoc = max(heredoc, unsure)
    return _Shell(tail, ran, checks, heredoc, changed, whole, started,
                  0.0 if whole or not calls else min(calls.values()),
                  latest if scan and not background and isinstance(agent, str) else 0.0, found, read)


def _by_shell(record: edit_record.EditRecord, shell: _Shell, unseen: bool = False) -> list:
    """The changed files that changed while one of the agent's shell calls ran and no file tool wrote; a change at any
    other time is someone else's, and `unseen` keeps one from before the part of a long transcript that was read."""
    by_tool, ran = record.tool_writes(), _spans((start - _COARSE, end) for start, end in shell.ran.values())
    return [(at, path, size) for at, path, size in shell.changed
            if (_within(at, ran) or unseen and at < shell.unseen)
            and not any(abs(wrote - at) < 0.01 and was == size for wrote, was in by_tool)]


def _spans(windows) -> tuple[list, list]:
    """The starts and ends of the windows, in order, with overlaps made one, so each of thousands of files is looked up,
    not compared with thousands of calls."""
    starts, ends = [], []
    for start, end in sorted(windows):
        if ends and start <= ends[-1]:
            ends[-1] = max(ends[-1], end)
        else:
            starts.append(start)
            ends.append(end)
    return starts, ends


def _within(at: float, spans: tuple[list, list]) -> bool:
    spot = bisect.bisect_right(spans[0], at) - 1
    return spot >= 0 and at <= spans[1][spot]


def _wrote_unchecked(hook_input: dict, shell: _Shell) -> float:
    """When an agent's shell last changed a project file that no check has run on since, else 0: a heredoc the command
    shows or a file a script wrote, which only the disk shows; a file changed while a check ran is that check's own
    output."""
    if shell.found is not None:
        return shell.found
    record = edit_record.load(hook_input.get("session_id"))
    checking = _spans((shell.ran[call][0] - _COARSE, shell.ran[call][1]) for call in shell.checks)
    wrote = record.newest_shell_write(shell.heredoc, (at for at, _, _ in _by_shell(record, shell, unseen=True)),
                                      lambda at: _within(at, checking))
    return 0.0 if not wrote or _check_started_in(hook_input, shell.tail or "", wrote, shell.read, 0) else wrote


@_one_run
@_or_else(_unscanned)
def handing_back(hook_input: dict) -> str | None:
    """The note kept for the main conversation about an agent handing its report back, if this made one; its shell's work
    is counted here too, so the stop that follows scans nothing."""
    shell = _shell(hook_input)
    wrote = _note_work(hook_input, shell)
    note = _unnamed(hook_input, shell)
    _keep_scan(hook_input, shell, wrote)
    return note


_SAFE_NAME = _Lazy(r"[\w./@+()\[\]-]{1,160}", re.ASCII)
_AGENT_NAME = _Lazy(r"[\w-]{1,80}", re.ASCII)
_NAMES_SHOWN = 8


def _shown(path: str, root: Path) -> str:
    try:
        return os.path.relpath(path, root).replace(os.sep, "/")
    except ValueError:  # on Windows, a file on another drive than the project
        return Path(path).as_posix()


def _unnamed(hook_input: dict, shell: _Shell) -> str | None:
    """Keeps a note for the main conversation, once per agent, of the project files changed while its shell ran and no
    file tool wrote; it comes from the disk because a report that names a file can still say it is untouched."""
    session_id, agent = hook_input.get("session_id"), hook_input.get("agent_id")
    record = edit_record.load(session_id)
    if not isinstance(agent, str) or agent in record.noted_agents():
        return None
    changed = {path: at for at, path, _ in _by_shell(record, shell)}
    try:
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or cfg.project_dir(hook_input)).resolve()
        names = {_shown(path, root): changed[path] for path in sorted(changed)}
    except (OSError, RuntimeError, ValueError):
        return None
    if not names:
        return None
    # A file name is text an agent or a script chose, so only a plain one is shown.
    plain = [name for name in names if _SAFE_NAME.fullmatch(name)][:_NAMES_SHOWN]
    shown = [f"`{name}`" for name in plain]
    more = len(names) - len(shown)
    listed = ", ".join(shown) + (f" and {more} more" if shown and more else f"{more} whose names can't be shown here" if more else "")
    # The number lets the main conversation ask the agent about one command. Calls that ran at once leave that
    # open, so a file changed during two gets no number.
    running = {name: [n for n, (start, end) in enumerate(shell.ran.values(), 1) if start <= names[name] <= end]
               for name in plain} if shell.whole else {}
    during = ", ".join(f"`{name}` during the {_nth(calls[0])}" for name, calls in running.items() if len(calls) == 1)
    who = f"agent `{agent}`" if _AGENT_NAME.fullmatch(agent) else "an agent"
    note = (f"Model Router: while {who} ran shell commands, these project files changed and no file tool wrote them: "
            f"{listed}.{f' Counting its shell commands in order, each changed while one ran: {during}.' if during else ''}"
            " Its report may leave them out, so count them among what changed and look at any its brief didn't ask for.")
    return note if edit_record.keep_note(session_id, agent, note) else None


def _nth(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# A redirect into a file: `> notes.md`, `>> "docs/a b.md"`, `1>`, `&>`, `>|`. Not `2>`, `>&2` or `<<`.
_REDIRECT = _Lazy(r"""(?:(?<![<>&\d])|(?<![\w<>&])1|(?<![<>&])&)>>?(?:\||&(?![\d-]))?[ \t]*(?:"([^"\n]+)"|'([^'\n]+)'|([^\s'"<>|&;()]+))""")
# A PowerShell here-string opens on a line ending in `@'` or `@"` and closes on a line starting with `'@` or `"@`.
_HERE_STRING_OPEN = _Lazy(r"""(?:^|[ \t=(,])@(['"])[ \t]*$""")
# `tee` is Tee-Object's alias, so it counts only as the first word of a statement.
_POWERSHELL_WRITER = _Lazy(r"(?:\b(?:set-content|add-content|out-file|tee-object)\b|^\s*tee(?![\w-]))(.*)", re.IGNORECASE)
_POWERSHELL_PATH_FLAGS = {"-path", "-filepath", "-literalpath"}
_POWERSHELL_SWITCHES = {"-nonewline", "-force", "-append", "-passthru", "-noclobber", "-confirm", "-whatif",
                        "-asbytestream", "-usetransaction", "-verbose", "-debug"}
# Quoted text is matched first, so a `>` inside it is not read as a redirect.
_QUOTED_OR_REDIRECT = _Lazy(r"""'[^']*'|"(?:`.|[^"`])*"|""" + _REDIRECT.pattern)
# The writer's own statement: up to the first `;`, `|` or `&` outside quotes.
_STATEMENT = _Lazy(r"""(?:'[^']*'|"[^"]*"|[^;|&'"])*""")


def _outside_here_strings(lines: list[str]) -> set[int]:
    """The lines of a PowerShell command that are not the text inside a here-string (the lines that open and close one
    included); empty when it holds none."""
    outside, closer, held = set(), None, False
    for n, line in enumerate(lines):
        if closer and not line.lstrip().startswith(closer):
            continue
        outside.add(n)
        opened = None if closer else _HERE_STRING_OPEN.search(line)
        closer, held = (opened.group(1) + "@" if opened else None), held or bool(opened)
    return outside if held else set()


def _without_here_strings(command: str) -> str:
    """A PowerShell command without the text inside its here-strings."""
    lines = command.splitlines()
    outside = _outside_here_strings(lines)
    return "\n".join(line for n, line in enumerate(lines) if n in outside) if outside else command


def _here_string_targets(line: str) -> list[str]:
    """The files a line writes: `$text | Set-Content notes.md`, `Out-File -Append -FilePath notes.md`, `> notes.md`."""
    targets = [next(filter(None, found.groups())) for found in _QUOTED_OR_REDIRECT.finditer(line) if any(found.groups())] if ">" in line else []
    found = _POWERSHELL_WRITER.search(line)
    if found and not re.search(r"[(`]", _STATEMENT.match(found.group(1)).group()):
        words = iter(next(iter(_parts(found.group(1))), []))
        for word in words:
            flag, _, value = word.partition(":")  # `-Path:notes.md`
            if flag.lower() in _POWERSHELL_PATH_FLAGS:
                word = value or next(words, "")
            elif word.startswith("-"):
                if ":" not in word and word.lower() not in _POWERSHELL_SWITCHES:
                    next(words, None)
                continue
            if word:
                targets.append(word)
            break
    elif found:  # a group or a backtick hides the path; a NUL counts as a path in the project
        targets.append("\0")
    return targets


def _move_target(words: list[str]) -> str | None:
    """The folder a PowerShell move names: its first word that is no flag, or the value of `-Path:` or `-LiteralPath:`."""
    return next((word.partition(":")[2] if word.startswith("-") else word for word in words[1:]
                 if not word.startswith("-") or word.lower().startswith(("-path:", "-literalpath:"))), None)


def _moved_to(line: str, base: str | None, pushed: list) -> str | None:
    """Where a PowerShell line leaves the working directory, relative to the project, given where it was; `pushed` holds
    the folder each push left, for a pop to go back to. A folder that can't be told is `$`."""
    for words in _parts(line):
        name = words[0].lower()
        if name in ("pop-location", "popd"):
            base = pushed.pop() if pushed else None
        elif name in _POWERSHELL_MOVES:
            if name in ("push-location", "pushd"):
                pushed.append(base)
            target = _move_target(words)
            if re.search(r"[$`]", target or ""):  # a variable or a command's output may be the project
                base = "$"
            elif target or name not in ("push-location", "pushd"):  # a push with no path stays where it is
                base = os.path.join(base, target) if base and target else target
    return base


# A word that is `cd`, `pushd`, `popd` or `tee` once its quotes and escapes are gone.
_MOVE_OR_TEE = _Lazy(r"""c["'\\]*d|p["'\\]*(?:u["'\\]*s["'\\]*h|o["'\\]*p)["'\\]*d|t["'\\]*e["'\\]*e""")
_SHELL_MOVES = frozenset({"cd", "pushd", "popd"})
_MOVED_TO = _Lazy(r"""(?<![\w./=-])(?:cd|pushd)[ \t]+((?:"[^"]{0,1024}"|'[^']{0,1024}'|\$\([^)]{0,1024}\)|[^\s;&|()])+)""")
_HINTS = _Lazy(r"""(?<!\))[^\s;&|()'"`,=]+""")  # `(...).Trim` is no folder
_SHELL_MOVE = _Lazy(r"(?<![\w./=-])(?:cd|pushd|popd)(?![\w./=-])")
# A pipe, `||` or a lone `&`: a move beside one may not happen in this shell. `cd x || exit` did, where a later line runs.
_PIPED = _Lazy(r"\|\|(?![ \t]*(?:exit|return)\b)|(?<!\|)\|(?!\|)|(?<![&>])&(?![&>])")
_BRANCH = _Lazy(r"^[ \t]*(?:if|for|while|until|case)\b", re.MULTILINE)
_ASSIGNED = _Lazy(r"""(?:^|[;&|({]|\bexport[ \t])[ \t]*(\w+)=("[^"]*"|'[^']*'|[^\s;&|]*)""", re.MULTILINE)
_NAMED = _Lazy(r"\$\{?(\w+)\}?")


def _hidden_move(lines: list[str], parts: dict) -> bool:
    """Whether a move in these lines can't be followed line by line: one in a group, a branch, a pipe, the background, a
    substitution or quotes that span lines, or one a shell reads from a heredoc."""
    followed = sum(words[0] in _SHELL_MOVES for found in parts.values() for words in found)
    if not followed and not any(_SHELL_MOVE.search(lines[n]) for n in parts):
        return False
    bare = _bare("\n".join(lines))
    named = len(_SHELL_MOVE.findall(bare))
    if not followed and not named:
        return False
    return bool(re.search(r"[()`]", bare) or _BRANCH.search(bare)) \
        or any(_PIPED.search(line) and _SHELL_MOVE.search(line) for line in bare.split("\n")) \
        or any(_base(word) in _SHELLS for found in parts.values() for words in found for word in words) \
        or named != followed


def _rooted(path: str) -> bool:
    """Whether a shell takes this path from a root, as Git Bash does `/tmp`, which Windows' isabs denies from Python 3.13 on."""
    return os.path.isabs(path) or path.startswith(("/", os.sep))


def _skips(path: str) -> bool:
    """Whether the disk scan leaves out this path for a folder's name in it."""
    return any(name.lower() in _NOT_WORK or name.startswith(".") and name.strip(".") for name in re.split(r"[/\\]", path))


def _filled(word: str, values: dict) -> str:
    """This word with the command's own plain assignments put in for its variables, down to 4 deep."""
    for _ in range(4):
        if "$" not in word or len(word) > _PATH_LIMIT:
            break
        word = _NAMED.sub(lambda name: values.get(name[1], name[0]), word)
    return word


@_or_else(True)
def _heredoc_writes(hook_input: dict, command: object, powershell: bool = False) -> bool | None:
    """Does this shell command write a project file through a heredoc, as `cat > notes.md <<EOF` does, or, in
    PowerShell, from a here-string? None when it writes one in a folder the command doesn't tell."""
    if not isinstance(command, str) or not powershell and "<<" not in command:
        return False
    # A lone `<<` has no heredoc before it to hide its line.
    lines = command.splitlines() if powershell else (_without_heredocs(command) if command.count("<<") > 1 else command).split("\n")
    readable = _outside_here_strings(lines) if powershell else set()
    moves = powershell and _MOVE_NAME.search(command.translate(_UNQUOTE).lower())  # no move word, no move to track
    base, pushed, spent, unsure, values, roots = None, [], 0, False, None, None
    way: list[str] = []  # the words that led to a folder the command doesn't tell
    if not readable:  # a Bash command, or one with no here-string that may hand a heredoc to a Bash
        lines = lines[:max((n + 1 for n, line in enumerate(lines) if _HEREDOC.search(line)), default=0)]
    parts = {} if readable else {n: _parts(line) for n, line in enumerate(lines) if _HEREDOC.search(line) or _MOVE_OR_TEE.search(line)}
    hidden = lost = not readable and _hidden_move(lines, parts)
    if hidden:
        way = [re.sub(r"""["']""", "", target) for n in parts for target in _MOVED_TO.findall(lines[n])]

    def reaches(path: str) -> bool:
        """`_in_project`, until the command has had more names resolved than the budget allows: then a write."""
        nonlocal spent
        if len(path) > _PATH_LIMIT:  # too long to resolve: counted, as a move this long is not followed
            return True
        cost = _names(path) + 3 * _names(str(cfg.project_dir(hook_input)))  # `_in_project` also resolves the cwd and both roots
        spent += cost
        return spent > _RESOLVE_BUDGET or not _charge(cost) or _in_project(hook_input, path)

    def skipped(word: str) -> bool:
        """Whether this word names a folder in the project that the disk scan leaves out, or may."""
        nonlocal values, roots
        if values is None and "$" in word:
            values = {name: value.strip("\"'") for name, value in _ASSIGNED.findall("\n".join(lines)) if len(value) <= _PATH_LIMIT}
            values.setdefault("HOME", "~")
        word = _native(_own_home(_filled(word, values or {})))
        if len(word) > _PATH_LIMIT:
            return True
        if not _skips(word):
            return False
        if re.search(r"\$|[)`][/\\]", word):
            return True
        if not reaches(word):
            return False
        # A project can itself stand under a dot folder, as an agent's worktree does, and the scan starts below that.
        roots = _scan_roots(hook_input)[0] if roots is None else roots
        found = _real(os.path.join(cfg.project_dir(hook_input), word))
        return found is None or not any(Path(found).is_relative_to(root) and not _skips(str(Path(found).relative_to(root))) for root in roots)

    def writes(path: str) -> bool:
        """Whether this target is surely a project file. One in a folder the command doesn't tell is only when the disk scan
        may leave it out."""
        nonlocal unsure
        if path.startswith("/dev/") or re.search(r"[$`]", path):  # a variable or a command's output could be anywhere
            return False
        path = path if path == "\0" else _own_home(path)
        if path == "\0" or lost and not _rooted(path):
            unsure, named = True, [path, *way]
            way.clear()  # each word is looked at once
            return any(skipped(word) for word in named)
        return reaches(os.path.join(base, path) if base else path)

    for n, line in enumerate(lines):
        if n in readable:
            if n and n - 1 not in readable:  # a closing `"@` would pair with a quote after it
                line = line.lstrip()[2:]
            for statement in filter(None, _STATEMENT.findall(line)):  # a move counts only for what comes after it
                lost, files = (base or "").startswith("$"), _here_string_targets(statement)
                if "\0" in files or lost and files:
                    way += _HINTS.findall(statement)
                if any([writes(path) for path in files]):
                    return True
                came, base = base, _moved_to(statement, base, pushed) if moves else base
                if base != came and (base or "").startswith("$"):
                    way += _HINTS.findall(statement)
        elif n in parts:
            # The shell leaves a quoted or escaped `~` as it is, so a move on that line may go to a folder of that name.
            quoted_tilde = "~" in line and re.search(r"""["'\\]~|~["'\\]""", line)
            for words in parts[n]:
                if words[0] not in _SHELL_MOVES:
                    continue
                target = words[1] if words[0] == "cd" and len(words) > 1 else "$"
                try:
                    known = not quoted_tilde and not re.search(r"[$`]|^-", target)
                    target = _native(_own_home(target)) if known else target
                    base = os.path.join(base or "", target) if known else base
                except ValueError:  # a NUL or a lone surrogate in the home folder's path
                    known = False
                lost = hidden or not known or lost and not _rooted(target)
                if lost and not hidden:
                    way += words[1:]
            if not _HEREDOC.search(line):
                continue
            files = [next(filter(None, found)) for found in _REDIRECT.findall(line)] if ">" in line else []
            files += [word for words in parts[n] if words[0] == "tee" for word in words[1:] if not word.startswith("-")]
            if quoted_tilde and any(path.startswith("~") for path in files):  # bash leaves that `~` alone, so it can't be read as the home
                return True
            if any([writes(_native(path)) for path in files]):
                return True
    return None if unsure else False


def _ran_until(tail: str | None, started: dict) -> list[tuple[float, float]]:
    """When each of these tool calls started and ended; one with no result in the transcript yet ended when the next call
    started, or is still running."""
    later = sorted(stamp for stamp, _ in _stamped(tail, '"tool_use"'))
    ended = transcript.rows(tail).ended(started)
    return [(start, ended.get(call) or next((stamp for stamp in later if stamp > start), store.now()))
            for call, start in started.items()]


_STAMP = _Lazy(r'"timestamp"\s*:\s*"([^"]+)"')


_STAMP_READ = 16 * 1024 * 1024  # how far into a transcript its first stamp is looked for, a long first row included


def _started(transcript_path: object) -> float:
    """When a transcript begins, or 0 when it can't be read."""
    try:
        with open(os.path.expanduser(str(transcript_path or "")), "rb") as fh:
            left = _STAMP_READ
            while left > 0 and (line := fh.readline(left)):
                left -= len(line)
                if found := _STAMP.search(line.decode("utf-8", "replace")):
                    return transcript.time_of(found.group(1))
        return 0.0
    except (OSError, ValueError):
        return 0.0


# Folders that hold dependencies, caches and build output, not an agent's work.
_NOT_WORK = frozenset({"node_modules", "__pycache__", "venv", "target", "dist", "build", "vendor"})
_FOLDS = os.name == "nt" or sys.platform == "darwin"  # git's guess on a volume with no repository config to read
_SECTION = _Lazy(r"\s*\[([^\]]*)\](.*)")
_HEADER = _Lazy(r'[-.A-Za-z0-9]+(?: "(?:[^"\\]|\\.)*")?')  # git's `name` or `name "subsection"`, nothing else
_KEY = _Lazy(r"\s*(?:[#;].*|[A-Za-z][-A-Za-z0-9]*(?:\s*[=#;].*)?\s*)?")  # a key git reads, with its value or comment
# A `#` or `;` starts a comment outside double quotes only. A quote left open runs to the end of the line.
_IGNORECASE = _Lazy(r'\s*ignorecase\s*(?:=\s*((?:[^#;"\\]|\\.|"(?:[^"\\]|\\.)*(?:"|$))*?))?\s*(?:[#;].*)?$', re.IGNORECASE)
_CONTINUED = _Lazy(r'(?:[^#;"\\]|\\.|"(?:[^"\\]|\\.)*")*\\')  # a value that goes on past its trailing backslash
_BOOLEANS = {**dict.fromkeys(("true", "yes", "on"), True), **dict.fromkeys(("false", "no", "off", ""), False)}
# Any other value git reads as C's strtoimax does in base 0, with a k, m or g unit, and refuses outside a 32-bit int.
_INTEGER = _Lazy(r"([+-]?)(0[xX][0-9a-fA-F]+|0[0-7]*|[1-9][0-9]*)([kKmMgG]?)")
# The scan stops at whichever comes first, so a slow disk or a long .gitignore can't run the hook into its timeout.
_SCAN_LIMIT, _SCAN_SECONDS = 20000, 3.0


def _scan_roots(hook_input: dict) -> tuple[list[Path], bool]:
    """The folders the disk scan starts in, and whether the project is one: a home folder or a drive root never is."""
    try:
        home = Path.home()
        project, cwd = (root if root != Path(root.anchor) and not os.path.samefile(root, home) else None for root in (
            Path(os.environ.get("CLAUDE_PROJECT_DIR") or cfg.project_dir(hook_input)).resolve(), cfg.project_dir(hook_input).resolve()))
    except (OSError, RuntimeError):
        return [], False
    # A cwd inside the project is scanned with it, unless a dot folder the scan skips holds it, as one does an
    # agent's worktree. A cwd above the project would bring in the folders beside it.
    apart = project and cwd and cwd != project and cwd not in project.parents and (
        project not in cwd.parents or any(part.startswith(".") for part in cwd.relative_to(project).parts))
    return [root for root in (project, cwd if apart or not project else None) if root], bool(project)


def _changed_on_disk(hook_input: dict, since: float, cut: list | None = None) -> list[tuple[float, str, int]]:
    """The time, path and size of each project file changed after `since`, less what .gitignore leaves out; a project
    past the scan limit reads as what the scan reached, and a home folder or drive root is never scanned. `cut` gets
    each folder not read to its end."""
    cut = [] if cut is None else cut
    # A file dated in the future would read as changed at every stop.
    found, now = [], store.now()
    roots, project = _scan_roots(hook_input)
    if not project:
        cut.append(None)
    for root in roots:
        found += _scan(root, since, now, cut)
    return found


def _folds(root: Path) -> bool:
    """Whether git matches ignore rules here without case: the repository's `core.ignorecase`, which `git init` sets
    from the volume, read from its config file; else `_FOLDS`."""
    git = root / ".git"
    pointer = store.read_head(git, 4096) or b""  # a worktree's `.git` is a file that names its own git folder
    if pointer.startswith(b"gitdir:"):
        git = root / os.fsdecode(pointer[7:].strip())
        common = (store.read_head(git / "commondir", 4096) or b"").strip()
        git = git / os.fsdecode(common) if common else git
    config = store.read_head(git / "config", _IGNORE_READ)
    if config is None:
        return _FOLDS
    lines = []
    for line in config.decode("utf-8-sig", "replace").splitlines():
        if lines and _CONTINUED.fullmatch(lines[-1]):
            lines[-1] = lines[-1][:-1] + line
        else:
            lines.append(line)
    folds, core = False, False  # git's default when the key is absent
    for line in lines:
        if section := _SECTION.match(line):
            if not _HEADER.fullmatch(section.group(1)):  # git refuses the whole file, so the scan counts the most
                return False
            core, line = section.group(1).lower() == "core", section.group(2)
        elif not _KEY.fullmatch(line):  # git refuses the whole file, e.g. on `x.ignorecase`
            return False
        if core and (key := _IGNORECASE.match(line)):
            value = key.group(1)
            folds = True if value is None else None if value.count('"') % 2 else _git_bool(value.replace('"', ""))
            if folds is None:  # a value git refuses to read
                return _FOLDS
    return folds


def _git_bool(value: str) -> bool | None:
    if value.lower() in _BOOLEANS:
        return _BOOLEANS[value.lower()]
    if not (number := _INTEGER.fullmatch(value)):
        return None
    sign, digits, unit = number.groups()
    base = 16 if digits[1:2] in ("x", "X") else 8 if digits[0] == "0" else 10
    digits = (digits[2:] if base == 16 else digits).lstrip("0") or "0"
    if len(digits) > 16:  # past 32 bits in any base, and Python's int() refuses over 4,300 digits
        return None
    amount = int(sign + digits, base)
    amount *= 1024 ** " kmg".index(unit.lower() or " ")
    return amount != 0 if -2 ** 31 <= amount < 2 ** 31 else None


_SAME_CHANGE = 0.05  # seconds between a file's write and change times that make them two changes


def _changed_in(info: os.stat_result, since: float, now: float) -> float | None:
    """The latest of a file's write and change times inside the window, or None: a rename, a copy that keeps times and an
    unpack move only its change time, and a mode change after the window must not hide a write inside it. Windows has no
    change time there, so it reads the creation time, which a copy that keeps the write time sets afresh."""
    if os.name == "nt":
        created = getattr(info, "st_birthtime", None)
        times = (info.st_mtime, info.st_ctime if created is None else created)
    else:
        times = (info.st_mtime, info.st_ctime)
    return max((at for at in times if since < at <= now), default=None)


def _scan(root: Path, since: float, now: float, cut: list | None = None) -> list[tuple[float, str, int]]:
    stop_at = time.monotonic() + _SCAN_SECONDS
    folds, posix = _folds(root), os.name != "nt"
    found, seen, stopped, real, pending = [], 0, False, set(), []
    try:
        top = os.stat(root) if posix else None
        moved_at, whole, device = (top.st_mtime, top.st_mtime_ns % 1_000_000_000 == 0, top.st_dev) if top else (0.0, True, 0)
    except OSError:
        moved_at, whole, device = 0.0, True, 0
    todo = [(str(root), 0, [], moved_at, whole, device)]
    start = len(str(root)) + 1

    def vouch(info) -> None:
        if posix and info.st_dev not in real and _real_birth(info):
            real.add(info.st_dev)
    while todo and not stopped:
        folder, depth, rules, moved_at, whole, device = todo.pop()
        # A folder whose own time moved and that holds no entry made with the move lost one: a delete leaves no file to stat.
        moved, explained, arrived = since < moved_at <= now, False, False
        # Rules a folder's own .gitignore holds come after its parents', so they win.
        rules = rules + own if (own := _ignore_rules(folder, depth, folds)) else rules
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    seen += 1
                    if seen > _SCAN_LIMIT or time.monotonic() > stop_at:
                        stopped = True
                        break
                    probe = moved and not explained and not arrived and entry.name != ".git"
                    if entry.name.startswith("."):
                        arrived = arrived or probe and _arrived(entry, moved_at, whole, None, vouch)
                        continue
                    parts = entry.path[start:].replace(os.sep, "/").split("/") if rules else None  # only a rule reads them
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            name = entry.name.lower() if folds else entry.name
                            if name not in _NOT_WORK and not _ignored(parts, rules, True) and not _junction(entry):
                                info = entry.stat(follow_symlinks=False) if posix else None
                                todo.append((entry.path, depth + 1, rules, info.st_mtime if info else 0.0,
                                             not info or info.st_mtime_ns % 1_000_000_000 == 0, info.st_dev if info else 0))
                                if info:
                                    vouch(info)
                                arrived = arrived or probe and bool(info) and _arrived(entry, moved_at, whole, info, vouch)
                            else:
                                arrived = arrived or probe and _arrived(entry, moved_at, whole, None, vouch)
                            continue
                        info = entry.stat(follow_symlinks=False)
                        vouch(info)
                    except OSError:
                        continue
                    at = _changed_in(info, since, now)
                    if at is None:
                        continue
                    if _ignored(parts, rules, False):
                        arrived = arrived or probe and _arrived(entry, moved_at, whole, info, vouch)
                    else:
                        explained = True
                        found.append((at, entry.path, info.st_size))
                        if since < info.st_mtime <= now and at - info.st_mtime > _SAME_CHANGE:  # a write, then a later mode change
                            found.append((info.st_mtime, entry.path, info.st_size))
        except OSError:
            continue
        if moved and not explained and not stopped:
            (pending if arrived else found).append((moved_at, folder, device if arrived else 0))
    if stopped and cut is not None:
        cut.append(root)
    tracked = _Tracked(root, since, stop_at, folds)
    for moved_at, folder, device in pending:
        # What explains the move is new entries only, so a delete shows only as a tracked name missing from the folder.
        gone = None if stopped or device not in real else tracked.missing(folder)
        found += [(moved_at, path, 0) for path in gone] if gone is not None else [(moved_at, folder, 0)]
    return found


def _arrived(entry: os.DirEntry, moved_at: float, whole: bool, info: os.stat_result | None = None, vouch=None) -> bool:
    """Whether an entry the scan doesn't report was made as its folder's time moved, so it, not a delete, moved it. Only a
    birth time says so: a write time can't, since an entry that was changed has one that is new too. Where the system
    keeps none, or the folder's time is in whole seconds, no entry explains the move."""
    if whole:  # a coarse clock puts an entry and the folder in one step
        return False
    try:
        info = info or entry.stat(follow_symlinks=False)
        born = _born(info)
    except OSError:
        return False
    if vouch:
        vouch(info)
    return born is not None and moved_at - 0.01 <= born <= moved_at + 0.25


def _born(info) -> float | None:
    """When the entry was made, or None where the system keeps no birth time or a mount reports 0."""
    born = getattr(info, "st_birthtime", 0)
    return born if born > 0 else None


def _real_birth(info) -> bool:
    """Whether the birth time is one: a mount that fills in its change time as the birth time never shows the two apart,
    while a real one differs on any entry written or changed after it was made."""
    born = _born(info)
    return born is not None and born != info.st_ctime


_INDEX_EXTENSIONS = 32  # git writes a handful, so more reads as no index
_INDEX_BYTES = 16 * 1024 * 1024  # a larger index is read as unreadable, which keeps the folder reported


class _Tracked:
    """The names a repository's index file tracks, read the first time a folder asks (gitformat-index). The file is read
    here and git is never run, as a repository can set a command for git to run."""

    def __init__(self, root: Path, since: float, stop_at: float, folds: bool = False):
        self.root, self.since, self.stop_at, self.folds, self.repo, self.keys = root, since, stop_at, folds, False, None

    def missing(self, folder: str) -> list[str] | None:
        """The paths tracked directly in `folder` that are gone from the disk, or None where the index can't say."""
        if time.monotonic() > self.stop_at:
            return None
        if self.repo is False:
            self.repo = self._read()
        if self.repo is None:
            return None
        top, paths = self.repo
        names = os.path.relpath(folder, top).split(os.sep)
        names = [] if names == ["."] else names
        try:
            for at in range(1, len(names) + 1):
                if time.monotonic() > self.stop_at or os.path.lexists(os.path.join(top, *names[:at], ".git")):
                    return None  # a repository of its own in the way: its files aren't in this index
        except ValueError:
            return None
        prefix = b"".join(os.fsencode(name) + b"/" for name in names)
        if self.folds and prefix and self._spelled_otherwise(paths, prefix):
            return None
        at, gone = bisect.bisect_left(paths, prefix), []
        while at < len(paths) and paths[at].startswith(prefix):
            if time.monotonic() > self.stop_at:
                return None
            name, slash, _ = paths[at][len(prefix):].partition(b"/")
            at = bisect.bisect_left(paths, prefix + name + b"0", at) if slash else at + 1  # past a folder's paths
            path = os.path.join(folder, os.fsdecode(name))
            try:
                os.lstat(path)
            except (FileNotFoundError, NotADirectoryError):
                if path not in gone[-1:]:
                    gone.append(path)
            except (OSError, ValueError):
                return None
        return gone

    def _spelled_otherwise(self, paths: list[bytes], prefix: bytes) -> bool:
        """Whether more paths sit under this folder with case and Unicode form folded than with its exact bytes, as where the
        index says `docs` and the disk says `Docs`, or the disk keeps the other form of an accent. Also true past the deadline."""
        import unicodedata
        if self.keys is None:
            keys = []
            for at, path in enumerate(paths):
                if not at % 4096 and time.monotonic() > self.stop_at:
                    return True
                keys.append(unicodedata.normalize("NFC", path.decode("utf-8", "surrogateescape")).casefold())
            self.keys = sorted(keys)
        key = unicodedata.normalize("NFC", prefix.decode("utf-8", "surrogateescape")).casefold()
        exact = bisect.bisect_left(paths, prefix[:-1] + b"0") - bisect.bisect_left(paths, prefix)
        return exact != bisect.bisect_left(self.keys, key[:-1] + "0") - bisect.bisect_left(self.keys, key)

    def _read(self) -> tuple[Path, list[bytes]] | None:
        for top in (self.root, *self.root.parents):
            try:
                mode = os.lstat(top / ".git").st_mode
            except (FileNotFoundError, NotADirectoryError):
                continue
            except (OSError, ValueError):
                return None
            break
        else:
            return self.root, []  # no repository: nothing is tracked, so no name can be missing
        if stat.S_ISDIR(mode):
            index = top / ".git" / "index"
        elif stat.S_ISREG(mode) and (pointer := store.read_head(top / ".git", 4096) or b"").startswith(b"gitdir:"):
            index = top / os.fsdecode(pointer[7:].strip()) / "index"  # a worktree's `.git` file names its own git folder
        else:
            return None
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(str(index), flags)
        except (FileNotFoundError, NotADirectoryError):
            return top, []
        except (OSError, ValueError):
            return None
        try:
            fh = open(fd, "rb")
        except OSError:
            os.close(fd)  # `open` leaves a descriptor it refuses, as a folder's, open
            return None
        try:
            with fh:
                info = os.fstat(fd)  # the time of the file read, so a newer index can't slip in between a check and the read
                # An index written since the window began may have dropped the name with the file, as `git rm` does.
                if not stat.S_ISREG(info.st_mode) or info.st_mtime > self.since:
                    return None
                raw = fh.read(_INDEX_BYTES + 1)
        except OSError:
            return None
        paths = None if len(raw) > _INDEX_BYTES else _index_paths(raw, self.stop_at)
        return None if paths is None else (top, paths)


def _index_paths(raw: bytes, stop_at: float) -> list[bytes] | None:
    """The sorted paths a git index file of version 2, 3 or 4 tracks, less those marked skip-worktree, or None for a file
    this doesn't read: a failed checksum, a bad entry, a sparse directory or any extension git requires, such as a split index."""
    if len(raw) < 32 or raw[:4] != b"DIRC" or int.from_bytes(raw[4:8], "big") not in (2, 3, 4):
        return None
    import hashlib
    version, count = int.from_bytes(raw[4:8], "big"), int.from_bytes(raw[8:12], "big")
    size = next((n for n, make in ((20, hashlib.sha1), (32, hashlib.sha256)) if make(raw[:-n]).digest() == raw[-n:]), 0)
    if not size:
        return None
    end, at, name, paths, total = len(raw) - size, 12, b"", [], 0
    try:
        for entry in range(count):
            if not entry % 4096 and time.monotonic() > stop_at:
                return None
            start, flags = at, int.from_bytes(raw[at + 40 + size:at + 42 + size], "big")
            at += 42 + size
            extended = 0
            if flags & 0x4000:
                if version == 2:
                    return None
                extended, at = int.from_bytes(raw[at:at + 2], "big"), at + 2
            if int.from_bytes(raw[start + 24:start + 28], "big") & 0o170000 == 0o040000:
                return None
            if version == 4:
                byte = raw[at]
                drop, at = byte & 127, at + 1
                for _ in range(4):
                    if byte & 128:
                        byte, at = raw[at], at + 1
                        drop = ((drop + 1) << 7) | (byte & 127)
                if byte & 128 or drop > len(name):
                    return None
                stop = raw.index(b"\0", at)
                name, at = name[:len(name) - drop] + raw[at:stop], stop + 1
            else:
                stop = raw.index(b"\0", at)
                name, at = raw[at:stop], start + ((stop - start + 8) & ~7)
            total += len(name)
            if at > end or len(name) > 4096 or total > 2 * _INDEX_BYTES:  # version 4 can expand a few bytes to a long name
                return None
            if not extended & 0x4000:  # skip-worktree: left out of the checkout, so not on the disk
                paths.append(name)
        for _ in range(_INDEX_EXTENSIONS + 1):  # an extension git requires has a lower case first letter
            if at >= end:
                break
            if at + 8 > end or not b"A" <= raw[at:at + 1] <= b"Z" or time.monotonic() > stop_at:
                return None
            at += 8 + int.from_bytes(raw[at + 4:at + 8], "big")
        else:
            return None
    except (IndexError, ValueError):
        return None
    if at != end:
        return None
    paths.sort()
    return paths


# A line past these is no path a project has, and would only cost time to match.
_IGNORE_READ, _IGNORE_RULES, _IGNORE_LINE, _IGNORE_NAMES = 256 * 1024, 1000, 255, 16


class _Rule(NamedTuple):
    """One .gitignore line."""
    names: tuple  # a pattern for each name of the path, None for `**`: any folders or none
    anywhere: bool  # the line has no slash, so its one name matches at any depth
    folders: bool  # it matches only a folder
    exception: bool
    depth: int  # how many folders down the .gitignore that holds it is, since its slashes start there


_junction = store.junction


def _ignore_rules(folder: str, depth: int, folds: bool) -> list[_Rule]:
    """A folder's .gitignore, each name matched alone as fnmatch reads it, so no pattern can make a match run long."""
    # shortcut: no backslash escapes. Read them once a project's ignored output still shows up.
    path = os.path.join(folder, ".gitignore")
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):  # git doesn't follow a .gitignore that is a symlink; on Windows this check is all there is
            return []
    except (OSError, ValueError):
        return []
    head = store.read_head(path, _IGNORE_READ, follow=False) or b""
    rules = []
    for line in (line.strip() for line in head.decode("utf-8-sig", "replace").splitlines()[:_IGNORE_RULES]):
        pattern = line.lstrip("!").rstrip("/")
        split = pattern.strip("/").split("/")
        split = [name for at, name in enumerate(split) if name != "**" or not at or split[at - 1] != "**"]
        if not pattern.strip("/") or line.startswith("#") or len(line) > _IGNORE_LINE or len(split) > _IGNORE_NAMES:
            continue
        try:
            names = tuple(None if name == "**" else re.compile(fnmatch.translate(name), re.IGNORECASE if folds else 0)
                          for name in split)
        except re.error:
            continue
        if len(names) > 1 and names[-1] is None:  # `docs/**` is what is inside docs, not docs itself
            names = names[:-1] + (re.compile(fnmatch.translate("*")), None)
        rules.append(_Rule(names, "/" not in pattern and names[0] is not None, line.endswith("/"), line.startswith("!"),
                           depth))
    return rules


def _ignored(parts: list[str], rules: list[_Rule], folder: bool) -> bool:
    """Does the last rule that matches this file or folder leave it out? The folders above it were tried on the way down."""
    ignored = False
    for rule in rules:
        if (folder or not rule.folders) and (rule.names[0].match(parts[-1]) if rule.anywhere
                                             else _fits(rule.names, parts[rule.depth:])):
            ignored = not rule.exception
    return ignored


def _fits(names: tuple, parts: list[str]) -> bool:
    """Do the path's names fit the rule's, one for one from the root?"""
    if None not in names:
        return len(names) == len(parts) and all(name.match(part) for name, part in zip(names, parts))
    at = _past(names, {0})  # how many of the rule's names the path so far may have used
    for part in parts:
        at = _past(names, {i + (names[i] is not None) for i in at
                           if i < len(names) and (names[i] is None or names[i].match(part))})
    return len(names) in at


def _past(names: tuple, at: set) -> set:
    """`**` may stand for no folder at all."""
    for i in sorted(at):
        while i < len(names) and names[i] is None:
            i += 1
            at.add(i)
    return at


def _reviews(agent_type: object) -> bool:
    """An agent whose own name says it reviews, such as `model-router:reviewer` or `code-reviewer`, not `preview`."""
    return bool(re.search(r"(?<![a-z])review", str(agent_type or "").rsplit(":", 1)[-1].lower()))


def _stamped(tail: str | None, marker: str) -> Iterator[tuple[float, dict]]:
    """Each tool_use block in a transcript's tail with the time of its row, skipping rows with no readable time."""
    for stamp, block in transcript.rows(tail).stamped(marker):
        yield stamp, _slashed(block)


def _slashed(block: dict) -> dict:
    """A PowerShell call with its backslashes as slashes: there a backslash splits a path and escapes nothing."""
    given = block.get("input")
    if block.get("name") != "PowerShell" or not isinstance(given, dict) or not isinstance(given.get("command"), str):
        return block
    return {**block, "input": {**given, "command": given["command"].replace("\\", "/")}}


def _read_since(tail: str | None, since: float) -> bool:
    return any(block.get("name") in ("Read", "Grep", "Glob") for stamp, block in _stamped(tail, '"tool_use"') if stamp >= since)


def _told_at(tail: str | None, since: float, started: float) -> float:
    """When the agent was first briefed at or after `since`, since a message the main conversation sends on briefs it anew."""
    return min((at for at in [started, *transcript.rows(tail).briefed()] if at >= since), default=float("inf"))


_ARITHMETIC = _Lazy(r"(\$|(?:^|[;&|(`{\n])[ \t]*)(\(\((?:[^()$`]|\$(?!\()|\([^()$`]*\))*\)\))")
_ARITH_TOKEN = _Lazy(r"\s*(?:(\d[\w.#@]*)|([A-Za-z_]\w*)|(\$(?:[A-Za-z_]\w*|\{[^{}$]*\}|[0-9?#!@*$-]))"
                          r"|(\*\*=?|<<=?|>>=?|\+\+|--|&&|\|\||[<>!=]=|[-+*/%&|^]=|[-+*/%&|^~!<>=?:,()]))")
_ARITH_NUMBER = _Lazy(r"0[xX][0-9a-fA-F]*|0[0-7]*|[1-9]\d*")
_ARITH_BASED = _Lazy(r"(\d+)#([0-9A-Za-z]+)")
_ARITH_ZERO = _Lazy(r"0+|0[xX]0*")
_EVAL_DASHES = _Lazy(r"((?<![^\s;&|(`{])(?:builtin[ \t]+)?)eval[ \t]+--(?=[ \t])")
_BUILTIN_EVAL = _Lazy(r"(?<![^\s;&|(`{])(builtin[ \t]+)(?=eval(?![\w.-]))")
_JUDGE_LIMIT = 100_000  # a command longer than this is read as it is, with no look at whether the shell refuses it
# A redirect with no target. Each operator comes before the look back at what stands before it, so a search skips
# straight to a `<`, `>` or `&`.
_NO_TARGET = _Lazy("(?:" + "|".join(rf"{re.escape(op)}(?<![<>&|]{re.escape(op)})" for op in (
    "<<<", "<<", "<>", ">>", ">&", "<&", ">|", ">", "<", "&>>", "&>")) + r")(?![<>&|])[ \t]*(?=$|[;&|)])")
_LIST_OPERATORS = _Lazy(r"(?:&&|\|\|)[ \t]*(?:&&|\|\||\||;|&(?![&>]))|;[ \t]+&(?![&>])|&(?<![<>&|]&)[ \t]+&(?![&>])")
_COMMAND_LEAD = r"(?:^|[;&|(`\n]|(?<![^\s;&|(`])(?:then|do|else|elif|if|while|until|\{))[ \t]*"
_TIME_LEAD = r"(?:^|[;(`\n]|(?<!\|)&|(?<=\|)\||(?<![^\s;&|(`])(?:then|do|else|elif|if|while|until|\{))[ \t]*"  # `time` after a `|` is a stage, no keyword
# Operators that stand where no command is: a `;` or `&` before `&&` or `|` (`pytest; && x`, `pytest & | x`), a spaced `; ;`, a
# `;;;`, a `>&&`, `&&`, `||` or `|` right before `then`, `do`, `fi`, `}` or `;;`, and `!` or `time` before any of them.
_STOP_PARTS = (
    r"(?:;(?<!;;)(?![;&])|&(?<![<>&|]&)(?![&>]))[ \t]*(?:&&|\|)|;;?&?[ \t]*(?:&&|\|)|;(?<!;;)[ \t]+;(?![;&])|;;;|[<>]&&",
    r"(?:&&|\|\||(?<![<>])\|&?)[ \t]*(?:then|do|else|elif|fi|done|esac|\}|;;)(?![^\s;&|()])",
    rf"(?:{_COMMAND_LEAD}!|{_TIME_LEAD}time)(?:[ \t]+(?:!|time|-p))*[ \t]*(?:&&|\|\||\|&?|&(?![>&]))",
    r"(?<!\|)\|&?[ \t]*time(?:[ \t]+(?:!|time|-p))*[ \t]*(?:\|\||\|&?|&(?![>&]))")
_STOP_THEN_OPERATOR = _Lazy("|".join(_STOP_PARTS))
# With a `case` on the line, a keyword after a `|` may be a pattern word, as in `a|do)`.
_STOP_GUARDS = tuple(re.compile(pattern) for pattern in (  # each starts on a literal, so the scan is quick
    r";[ \t]*[;&|]", r"&(?![&>])[ \t]*[&|]", r"[<>]&&", r"[&|][ \t]*(?:then|do|else|elif|fi|done|esac|\})", r"![ \t]*[&|]",
    r"time[ \t]*(?:-p[ \t]*)*[&|]"))
_STOP_THEN_OPERATOR_IN_CASE = _Lazy("|".join((_STOP_PARTS[0], _STOP_PARTS[1] + r"(?![ \t]*[|)])", _STOP_PARTS[2], _STOP_PARTS[3])))


def _stop_then_operator(skeleton: str, case: bool) -> bool:
    """Does a list operator, or a `!` or `time`, stand where the shell refuses it, as in `pytest; && true`?"""
    return any(guard.search(skeleton) for guard in _STOP_GUARDS) and bool(
        (_STOP_THEN_OPERATOR_IN_CASE if case else _STOP_THEN_OPERATOR).search(skeleton))

_LEADING_OPERATOR = _Lazy(r"[ \t]*(?:&&|\|\||\|(?!&)|;(?!;)|&(?![&>]))")
# A function defined after a word of its own command, as in `x=1 f() { :; }` or `command f() { :; }`, which a shell refuses.
_KEYWORDS_BEFORE_FUNCTION = r"(?:then|do|else|elif|if|while|until|function|!|\{)(?=[ \t])"
_PREFIXED_FUNCTION = _Lazy(
    r"(?:^|[;&|()`\n])[ \t]*(?:" + _KEYWORDS_BEFORE_FUNCTION + r"[ \t]+)*(?:"
    r"(?:(?!" + _KEYWORDS_BEFORE_FUNCTION + r")[^\s;&|()<>{}]+[ \t]+)+[^\s;&|()<>{}=]+[ \t]*\(\)"
    r"|(?:[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=[^\s;&|()<>{}]*[ \t]+)+function[ \t]+[^\s;&|()<>{}]+)")
_ARGUMENT_FUNCTION = _Lazy(  # `echo function f { :; }`: a definition keyword after a command word is a plain word, but the body still parses
    r"(?:^|[;&|()`\n])[ \t]*(?:" + _KEYWORDS_BEFORE_FUNCTION + r"[ \t]+)*(?:(?!" + _KEYWORDS_BEFORE_FUNCTION + r")[^\s;&|()<>{}]+[ \t]+)+"
    r"function[ \t]+[^\s;&|()<>{}]+[ \t]*(?:\(\)[ \t]*)?\{(?=[ \t])")
_ASSIGNED_FUNCTION = _Lazy(r"(?<![^\s;&|({])[A-Za-z_]\w*\+?=[^\s;&|()<>]+\(\)")  # `f=1() { :; }`, which every shell refuses
_OPEN_BRACE_NAME = _Lazy(r"(?<![^\s;&|(`{])function[ \t]+\{[ \t]*(?:$|[;&|)])")  # `function {` with no name or body
_GLUED_BRACE = _Lazy(r"(?:^|[\s;&|(){}])function[ \t]+[^\s;&|()<>{}]+\{")  # `function f{`, which bash refuses
_LONE_AMP = _Lazy(r"&(?<![&<>|]&)(?![&>])")  # an `&` that is no `&&`, `>&` or `&>`
_AMP_AFTER_WORD = _Lazy(r"&(?<![&<>|;]&)(?![&>])")
_AMP_SEMICOLON = _Lazy(r"(?<![<>&|])&[ \t]*;(?![;&])")  # `pytest &;`
# A command of only assignments and redirects sent to the background, as in `x=$(pytest) & echo a`, which zsh refuses.
_ASSIGN_WORD = r"[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()<>])*"
_REDIRECT_WORD = r"\d*(?:>>|>&|<&|>\||<<<|<<|<>|>|<|&>>|&>)[ \t]*[^\s;&|()<>]+"
_BACKGROUND_ASSIGN = _Lazy(
    r"(?:^|(?<![<>])(?:[;|()]|&(?!>)))[ \t]*(?:(?:!|time|then|do|else|elif|if|while|until|\{)[ \t]+)*"
    rf"(?:(?:{_ASSIGN_WORD}|{_REDIRECT_WORD})[ \t]+)*(?:{_ASSIGN_WORD}|{_REDIRECT_WORD})[ \t]*(?<![&<>|])&(?![&>])")
_BARE_FUNCTION = _Lazy(r"(?:^|[;&|(\n])[ \t]*function(?:[ \t]+(?!\{(?:[ \t;&|]|\Z))[^\s;&|()<>]+(?:[ \t]*\(\))?)?[ \t]*(?:\Z|[;&|])")  # `function` with no body
# A group in command position, blanked inside: after a separator, `{`, `!` or a keyword.
_EMPTY_GROUP = _Lazy(r"(?:^|[;&|({!]|(?<![^\s;&|(])(?:if|then|else|elif|do|while|until|time))[ \t]*\((x*)\)")
_SEPARATOR = r"(?<![<>&|])(?:&&|\|\||[;&|(])[ \t]*"  # not the `|` of `>|` or the `&` of `>&`
# A keyword stands after a separator, or after `then`, `time`, `!` or `{`; `fi` and `done` also after a group's close.
_KEYWORD_LEAD = r"(?:(?:then|do|else|time|!|\{)[ \t]+)*"
_KEYWORD_END = r"(?=$|[ \t;&|()<>])"  # so `if-ok` and `select-editor` are commands
_CLOSERS = _Lazy(rf"(?:^[ \t]*|{_SEPARATOR}|\)[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+){_KEYWORD_LEAD}(fi|done|esac){_KEYWORD_END}")
_OPENERS = _Lazy(rf"(?:^[ \t]*|{_SEPARATOR}|\)[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+){_KEYWORD_LEAD}(if|for|while|until|select|case){_KEYWORD_END}")
_KEYWORD = _Lazy(r"\b(?:if|for|while|until|select|case|then|do|else|elif|fi|done|esac)\b")
_MIDDLES = _Lazy(rf"(?:^[ \t]*|{_SEPARATOR}|\)[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+){_KEYWORD_LEAD}(then|do|else|elif){_KEYWORD_END}")
_FD_REDIRECTS = _Lazy(r"(?<![\w&<>])\d*[<>]&[\d-]+|&>>?|>\|")  # redirects whose `&` or `|` is no separator
_SAFE_DUP = _Lazy(r"\d*[<>]&(?:0*[0-2]|-)(?![\d-])")  # a dup onto 0, 1 or 2, or a close, which cannot fail


def _masked(text: str) -> str:
    """The text with the redirects whose `&` or `|` is no separator masked, a dup that cannot fail apart from the others."""
    if "<&" not in text and ">&" not in text and "&>" not in text and ">|" not in text:
        return text  # no redirect of those forms to mask
    return re.sub(r"[<>]&", "\x01\x01", _FD_REDIRECTS.sub(
        lambda found: ("\x02" if _SAFE_DUP.fullmatch(found[0]) else "\x01") * len(found[0]), text))


_SKELETON_PLAIN = _Lazy(r"(?:[^\\'\"$`(<>#]|[<>](?!\()|\$(?![('{])|(?<=[^ \t;&|(<>])#)+")
_SKELETON_GROUPED = _Lazy(r"(?:[^\\'\"$`()}<>#]|[<>](?!\()|\$(?![('{])|(?<=[^ \t;&|(<>])#)+")
_SKELETON_QUOTED = {"'": re.compile(r"[^']+"), '"': re.compile(r"[^\\\"$`]+"), "$'": re.compile(r"[^\\']+")}


def _skeleton(text: str, spans: list[tuple[int, int]] | None = None) -> str | None | bool:
    """The command with quoted words, substitutions and the inside of groups blanked to `x`, one character for each of its
    own. None when a quote never closes, so the shell refuses it; False when the quoting is too odd to judge. Into
    `spans` go the start and end of what each group and substitution holds, outside any other but a double quote."""
    out, stack, i, groups, opened = ["x"] * len(text), [], 0, 0, {}
    while i < len(text):
        top = stack[-1] if stack else ""
        if plain := (_SKELETON_QUOTED[top] if top in _SKELETON_QUOTED else _SKELETON_GROUPED if top
                     else _SKELETON_PLAIN).match(text, i):  # a run of text no branch below reads
            if not top:
                out[i:plain.end()] = plain.group()
            i = plain.end()
            continue
        c = text[i]
        if top == "'":
            if c == "'":
                stack.pop()
        elif top in ('"', "$'"):
            if c == "\\":
                i += 1
            elif c == top[-1]:
                stack.pop()
            elif top == '"' and text.startswith(("$(", "${"), i):
                if spans is not None and text[i + 1] == "(" and _span_level(stack) and not text.startswith("$((", i):
                    opened[len(stack)] = i + 2  # `$((` is arithmetic, which holds no command
                stack.append(")" if text[i + 1] == "(" else "}")
                i += 1
            elif top == '"' and c == "`":
                return False
        elif c == "\\":
            i += 1
        elif c in "'\"":
            stack.append(c)
        elif text.startswith("$'", i):
            stack.append("$'")
            i += 1
        elif c == "`" and not stack:
            end = text.find("`", i + 1)
            if end < 0 or any(mark in text[i + 1:end] for mark in "\\'\""):
                return False  # how a quote or a backslash reads inside backticks differs between the shells
            if spans is not None:
                spans.append((i + 1, end))
            i = end + 1
            continue
        elif c == "`" or text.startswith(("((", "$(("), i):
            return False
        elif text.startswith(("$(", "<(", ">("), i):
            if spans is not None and (not stack or _span_level(stack)):
                opened[len(stack)] = i + 2
            stack.append(")")
            i += 1
        elif text.startswith("${", i):
            stack.append("}")
            i += 1
        elif c == "(":
            out[i] = "(" if groups == len(stack) else "x"
            if spans is not None and not stack:
                opened[0] = i + 1
            stack.append("G")
            groups += 1
        elif c in ")}" and top == {")": ")", "}": "}"}[c] or c == ")" and top == "G":
            out[i] = ")" if top == "G" and groups == len(stack) else "x"
            groups -= stack.pop() == "G"
            if c == ")" and len(stack) in opened:
                spans.append((opened.pop(len(stack)), i))
        elif c == "#" and top != "}" and (i == 0 or text[i - 1] in " \t;&|(<>"):
            if stack and "}" not in stack:
                return None  # the comment runs to the line's end, past the `)` that would close the group
            out[i:] = " " * (len(text) - i)  # a comment is no word
            break
        elif not stack:
            out[i] = c
        i += 1
    if stack:  # a quote, group or substitution that never closes, which the shells refuse; `${x:-(}` is too odd to judge
        return None if "}" not in stack or all(kind in ("}", "'", '"', "$'") for kind in stack) else False
    return "".join(out)


def _span_level(stack: list[str]) -> bool:
    """Is a substitution opened here inside no group or substitution, only double quotes and `${...}`?"""
    return len(stack) <= 4 and all(kind in ('"', "}") for kind in stack)


_FUNCTION_KEYWORD = _Lazy(r"(?:^|[\s;&|(){}])function[ \t]+[^\s;&|()<>{}]+[ \t]+$")


def _brace_context(skeleton: str, at: int) -> tuple[str, str]:
    """The character before `at`, past spaces, and the word that ends there, when it is under 6 characters long."""
    end = at - 1
    while end >= 0 and skeleton[end] in " \t":
        end -= 1
    start = end
    while start >= 0 and end - start < 6 and skeleton[start] not in " \t;&|()\n":  # the longest word read is 5
        start -= 1
    word = skeleton[start + 1:end + 1] if start < 0 or skeleton[start] in " \t;&|()\n" else ""
    return (skeleton[end] if end >= 0 else ""), word


def _opens_group(skeleton: str, at: int, before: str, word: str) -> bool:
    """Is the `{` at `at` a word in command position: after a separator, a keyword, a function's `()` or another `{`?"""
    return (not before or before in ";&|()\n" or word in ("then", "do", "else", "time", "!", "{", "if", "elif", "while", "until")
            or bool(_FUNCTION_KEYWORD.search(skeleton, max(0, at - 256), at)))


_ASSIGNED_WORD = _Lazy(r"[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=")
_ASSIGN_LEAD = _Lazy(r"(?:\A|[;&|(\n])[ \t]*(?:(?:export|typeset|declare)[ \t]+)?"
                          r"(?:[A-Za-z_]\w*=[^\s;&|()]*[ \t]+)*\Z")


_FUNCTION_NAME_WORD = _Lazy(r"(?<![^\s;&|(){}])function[ \t]+(?!\{(?:[ \t;&|]|\Z))([^\s;&|()<>]+)")


def _unclosed_braces(skeleton: str) -> bool:
    """Do the `{` that open a group and the `}` that close one fail to pair up, as bash or zsh reads them? A `{` counts as
    a word in command position, as `_opens_group` reads it. A `}` counts in bash after `;`, `&`, a newline or another
    `}`, and in zsh as a word anywhere."""
    opens = closes = anywhere = 0
    if "function" in skeleton:  # a name may hold braces: `function {a} { :; }`
        skeleton = _FUNCTION_NAME_WORD.sub(lambda found: found[0][:found.start(1) - found.start()] + "x" * len(found[1]), skeleton)
    for found in re.finditer(r"[{}]", skeleton):
        at, brace = found.start(), found[0]
        if skeleton[at + 1:at + 2] not in (("", " ", "\t", ";", "&", "|", ")", "<", ">") if brace == "}" else (" ", "\t", "(")):
            continue
        before, word = _brace_context(skeleton, at)
        if brace == "{" and _opens_group(skeleton, at, before, word):
            opens += 1
        elif brace == "}" and (at == 0 or skeleton[at - 1] in " \t;&|()\n"):
            anywhere += 1
            closes += before in ";&\n)" or word == "}"
        elif brace == "}":  # zsh refuses a word that ends in a `}` no `{` in it opens, as in `echo a}`
            k = at - 1
            while k >= 0 and skeleton[k] not in " \t;&|()<>\n":
                k -= 1
            if _ASSIGNED_WORD.match(skeleton, k + 1) and _ASSIGN_LEAD.search(("\0" if k > 256 else "") + skeleton[max(0, k - 256):k + 1]):
                continue  # `x=a}`, `export x=a}`: an assignment takes the brace as part of its value
            anywhere += skeleton.count("{", k + 1, at) < skeleton.count("}", k + 1, at) + 1
    return not opens == closes == anywhere


_WORD_BEFORE = _Lazy(r"([^\s;&|()<>]+)[ \t]+\Z")
_BEFORE_GROUP = frozenset({"if", "then", "else", "elif", "do", "while", "until", "time", "!", "{", "in"})  # may take a group
_AFTER_GROUP_WORD = _Lazy(r"[ \t]*([^\s;&|()<>]+|\()")
_AFTER_BRACE = _Lazy(r"(?:^|[;&|\n])[ \t]*\}[ \t]+([^\s;&|()<>]+)")
_AFTER_BRACE_FINE = frozenset({"always", "}"}).union({"then", "do", "else", "elif", "fi", "done", "esac", "if", "for", "while", "until", "select", "case"})
_AFTER_GROUP_FINE = frozenset({"then", "do", "else", "elif", "fi", "done", "esac", "}", "if", "for", "while", "until",
                               "select", "case"})


def _group_misplaced(skeleton: str, closes: set[int]) -> bool:
    """Does a `( )` group stand where the shell refuses it: glued to the word before it, as in `a(b)` or `echo *(.)`,
    which bash refuses, or with a word or a group right after its close, as in `(cd web) npm test` or `(x) (y)`, which
    every shell refuses? It reads only groups inside no other, since `_refused_inside` reads the rest. An array, a case
    pattern, a function's `()` with its body, a keyword and a redirect are fine."""
    opens: list[int] = []
    for found in re.finditer(r"[()]", skeleton):
        at = found.start()
        if found[0] == "(":
            if not opens and at and skeleton[at + 1:at + 2] != ")":
                if skeleton[at - 1] not in " \t;&|()<>=$`" and not (
                        skeleton[at - 1] == "{" and _opens_group(skeleton, at - 1, *_brace_context(skeleton, at - 1))):
                    return True  # a `{` that opens a group takes a `(` right after it
                low = max(0, at - 64)
                word = _WORD_BEFORE.search(skeleton, low, at)
                if word and (word.start() > low or not low or len(word[1]) > 6) and word[1] not in _BEFORE_GROUP:
                    return True  # `echo (a)` and `for x (a b)`
            opens.append(at)
            continue
        start = opens.pop() if opens else -1
        if opens or start < 0 or at in closes or skeleton[start - 1:start] == "=":
            continue
        after = _AFTER_GROUP_WORD.match(skeleton, found.end())
        if not after:
            continue
        word = after[1]
        if start + 1 == at:  # `f() { ...; }`, `f() (...)`
            if word not in ("{", "(") and word not in _AFTER_GROUP_FINE:
                return True
        elif word == "(" or word not in _AFTER_GROUP_FINE and not (
                re.fullmatch(r"\d+", word) and skeleton[after.end(1):after.end(1) + 1] in ("<", ">")):
            return True  # zsh refuses a `{fd}>f` on a group, and bash 3.2 on any compound command
    return False


_CASE_TOKEN = _Lazy(r";;&?|;&|[()|;&]|[^\s()|;&]+")
_COMMAND_START = frozenset({"", ";", "&", "|", "then", "do", "else", "elif", "if", "while", "until", "!", "{", "time"})
# A keyword that opens, right after a group's close: only a case pattern's `)` may stand there.
_GROUP_THEN_OPENER = _Lazy(rf"(?:(?<!\()(?P<paren>\))[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+)(?:(?:time|!)[ \t]+)*"
                                rf"(?:if|for|while|until|select|case){_KEYWORD_END}")


def _case_patterns(skeleton: str, stray: list[int] | None = None, loose: list[int] | None = None) -> tuple[set[int], set[int]]:
    """Where each word of a case pattern starts, as `do` in `case x in a|do)`, and where each `)` that ends one stands.
    Into `stray` go the `(` that is no pattern's first word, as in `x|(y)`, which the shells refuse, and into `loose` a
    `;;` or `;&` that stands outside every case."""
    words, closes, state, depth, prev, first = set(), set(), "", 0, "", False
    for token in _CASE_TOKEN.finditer(skeleton):
        word = token.group()
        if state == "pattern":
            if word == ")":
                closes.add(token.start())
                state, prev = "", ""
            elif first and word == "esac":  # `;; esac` ends the case
                state, prev, depth = "", "esac", depth - 1
            elif word not in ("(", "|"):
                words.add(token.start())
            elif word == "(" and not first and stray is not None:
                stray.append(token.start())
            first = False
        elif state == "subject":
            state = "in"
        elif state == "in":
            state, first, depth = ("pattern", True, depth) if word == "in" else ("", False, depth - 1)
        else:
            if word == "case" and prev in _COMMAND_START:
                state, depth = "subject", depth + 1
            elif word in (";;", ";&", ";;&"):
                if depth:
                    state, first = "pattern", True
                elif loose is not None:
                    loose.append(token.start())
            elif word == "esac" and depth and prev in _COMMAND_START:
                depth -= 1
            prev = word
    return words, closes


_CLOSE_PAREN = _Lazy(r"[ \t]*\)")
_ESAC_FIRST = _Lazy(r"(?<![^\s;&|(`])case[ \t]+[^;&|\n]{0,256}?[ \t]in[ \t]+esac[ \t]*\)")
_CASE_STATEMENT = _Lazy(r"(?<![^\s;&|(=`])case[ \t]+[^;&|\n]{0,256}?[ \t]in(?![^\s;&|()])")
# The same in command position: after a separator, a group's open, `!`, `time` or a keyword, not as a command's word.
_CASE_COMMAND = _Lazy(r"(?:^|[;&|(`\n]|\)[ \t]*\{|(?<![^\s;&|(`{])function[ \t]+[^\s;&|()<>{}]+[ \t]*\{)(?:[ \t]*(?:then|do|else|elif|if|while|until|time|!|\{)(?=[ \t]))*"
                           r"[ \t]*case[ \t]+[^;&|\n]{0,256}?[ \t]in(?![^\s;&|()])")


def _cases(command: str) -> int:
    """How many `case` statements the command holds: unquoted, and in command position."""
    if "case" not in command or not re.search(r"\bcase\b", command):
        return 0
    return min(len(_CASE_STATEMENT.findall(_bare(command))), len(_CASE_COMMAND.findall(command)))


def _refused(skeleton: str, command: str) -> bool:
    """Is this one-line command refused whole by the shell, by a syntax error that no earlier line leaves behind?"""
    words, closes = [], set()
    case = _cases(command)
    shown = not case or len(re.findall(r"\bcase\b", skeleton)) == len(re.findall(r"\bcase\b", command))  # none inside a group
    if _KEYWORD.search(skeleton):  # most commands hold none, and the three scans below cost a pass each
        stray: list[int] = []
        loose: list[int] = []
        patterns, closes = _case_patterns(skeleton, stray, loose) if case else (set(), set())
        if stray or case and ";;&" in skeleton or loose and shown:
            return True  # `case x in a|(b) ...`, `;;&`, which zsh and bash 3.2 refuse, and `case x in x) :;; esac; ;;`
        if any(not (found["paren"] and found.start("paren") in closes) for found in _GROUP_THEN_OPENER.finditer(skeleton)):
            return True  # `(x) if true; then ...` or `{ x; } for ...`
        if _LOOP_WORD_GROUP.search(skeleton):
            return True
        words = [word for at, word in sorted((found.start(1), found[1]) for scan in (_OPENERS, _CLOSERS, _MIDDLES)
                                             for found in scan.finditer(skeleton)) if at not in patterns]
        if case and shown and (any(found[1] == "esac" and found.start(1) not in patterns and _CLOSE_PAREN.match(skeleton, found.end())
                         for found in _CLOSERS.finditer(skeleton)) or _ESAC_FIRST.search(skeleton)):
            return True  # `esac)` and `case x in esac) ...`
    if ")" in skeleton and shown and _group_misplaced(skeleton, closes):
        return True  # `(cd web) npm test`, `echo *(.)`
    if "}" in skeleton and any(found[1] not in _AFTER_BRACE_FINE and not (found[1].isdigit() and skeleton[found.end(1):found.end(1) + 1] in ("<", ">"))
                               for found in _AFTER_BRACE.finditer(skeleton)):
        return True  # `{ pytest; } npm test`
    opened = [word for word in words if word in ("if", "for", "while", "until", "select", "case")]
    closed = [word for word in words if word in ("fi", "done", "esac")]
    middles = [word for word in words if word in ("then", "do", "else", "elif")]
    loops = sum(word in ("for", "while", "until", "select") for word in opened)
    if not (case and case > opened.count("case")) and _out_of_order(words):
        return True  # a `fi`, `done`, `then`, `do`, `else` or `elif` before what opens it
    if (middles.count("then") > opened.count("if") + middles.count("elif") or middles.count("do") > loops
            or ("else" in middles or "elif" in middles) and "if" not in opened):
        return True  # a `then`, `do`, `else` or `elif` with nothing to open it
    if (opened.count("if") > closed.count("fi") or opened.count("case") > closed.count("esac")
            or loops > closed.count("done") or re.search(r"(?:&&|\|\|)[ \t]*$", skeleton)
            or _unclosed_braces(skeleton)):
        return True  # an opener that never closes, or a list that ends in `&&`
    if "=(" in skeleton and _array_after_command(skeleton, command):
        return True  # `echo x=(a b)` or `$x=(a)`: an array only follows a keyword or a declaration, and needs a name
    if ("time" in skeleton or "!" in skeleton) and _ASSIGNED_TIME.search(skeleton):
        return True  # `x=1 time pytest` and `x=1 ! true`, which zsh refuses
    if "&" in skeleton and "=" in skeleton and _AMP_AFTER_WORD.search(skeleton) and _ASSIGNED_BACKGROUND.search(skeleton):
        return True  # `x=a & pytest`, which zsh refuses
    if _NO_TARGET.search(skeleton) or _LEADING_OPERATOR.match(skeleton) or _LIST_OPERATORS.search(skeleton) or _stop_then_operator(skeleton, case) or (
            "&" in skeleton and (_AMP_SEMICOLON.search(skeleton) or _LONE_AMP.search(skeleton) and _BACKGROUND_ASSIGN.search(skeleton))) or "function" in skeleton and (
            _BARE_FUNCTION.search(skeleton) or _GLUED_BRACE.search(skeleton) or _OPEN_BRACE_NAME.search(skeleton)):
        return True
    if ("()" in skeleton or "function" in skeleton) and (_ASSIGNED_FUNCTION.search(skeleton) or _PREFIXED_FUNCTION.search(skeleton) or _ARGUMENT_FUNCTION.search(skeleton)):
        return True
    if "(" in skeleton and any(not command[found.start(1):found.end(1)].strip() for found in _EMPTY_GROUP.finditer(skeleton)):
        return True  # `(); pytest` or `( )`, which bash refuses
    if case:  # its patterns end in `)` and its branches in `;;`
        return False
    return bool(";;" in skeleton or ";&" in skeleton or skeleton.count(")") > skeleton.count("(")
                or bool(closed) and not opened)


# A command of only assignments and redirects, with an assignment, that a lone `&` follows: zsh refuses `x=a & pytest`.
_ASSIGNED_BACKGROUND = _Lazy(
    r"(?:^|[;&|(`\n]|(?<![^\s;&|(])(?:then|do|else|elif|if|while|until|time|nocorrect|!|\{)(?=[ \t]))[ \t]*"
    r"(?:\d*[<>]{1,2}&?[^\s;&|()<>]+[ \t]+)*[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()<>])*"
    r"(?:[ \t]+(?:[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()<>])*|\d*[<>]{1,2}&?[^\s;&|()<>]+))*[ \t]*&(?![&>])")
# `time` after an assignment in command position.
_ASSIGNED_TIME = _Lazy(r"(?:^|[;&|(`\n]|(?<![^\s;&|(])(?:then|do|else|elif|if|while|until|time|!|\{)(?=[ \t]))[ \t]*"
                            r"(?:[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()])*[ \t]+)+(?:time(?=$|[\s;&|)])|!(?=[ \t]))")
_WORD_STOPS = _Lazy(r"[\s;&|()<>]")
_LIST_BREAKS = _Lazy(r"[;&|()\n]")
_ARRAY_TARGET = _Lazy(r"[A-Za-z_]\w*\+?")  # bash refuses a list for one element, as in `a[1]=(b)`
# A `(` among the words of a `for` or `select`, as in `for x in (a)`, past at most 64 words.
_LOOP_WORD_GROUP = _Lazy(r"(?<![^\s;&|(])(?:for|select)[ \t]+[^\s;&|()]+[ \t]+in(?:[ \t]+[^\s;&|()]+){0,64}[ \t]*\(")
_DECLARES = frozenset({"export", "typeset", "declare"})
_KEYWORD_WORDS = frozenset({"then", "do", "else", "!", "{", "time", "if", "elif", "while", "until"})


def _array_after_command(skeleton: str, command: str) -> bool:
    """Does an array assignment such as `x=(a b)` follow a command word, or a `=(` follow no name, as in `$x=(a)`, which
    bash refuses as a syntax error? Past flags and other assignments, an array may follow only a keyword or a
    declaration. It looks back 256 characters."""
    stops = [found.start() for found in _WORD_STOPS.finditer(skeleton)]  # where a word ends, and where a list breaks
    breaks = [found.start() for found in _LIST_BREAKS.finditer(skeleton)]
    for found in re.finditer(r"=\(", skeleton):
        at = found.start()
        k = bisect.bisect_left(stops, at)
        start = max(stops[k - 1] + 1 if k else 0, at - 256)
        if not _ARRAY_TARGET.fullmatch(command[start:at]):
            return True
        k = bisect.bisect_left(breaks, start)
        if start > 256 and not (k and breaks[k - 1] >= start - 256):
            return True
        words = skeleton[max(breaks[k - 1] + 1 if k else 0, start - 256):start].split()
        while words and (words[-1][:1] in ("-", "+") or _ARRAY_NAME.match(words[-1])):
            words.pop()
        if words and words[-1] not in _KEYWORD_WORDS and words[-1] not in _DECLARES:
            return True
    return False


# Each word carries its own look-behind, so the scan skips to the letters a word starts with.
_CONSTANT = _Lazy("(?:" + "|".join(rf"{word}(?<![^\s;&|(!]{word})" for word in (
    "true", "false", ":", "export", "declare", "typeset")) + r")(?![^\s;&|)])")
_EXEC_FIRST = _Lazy(r"(?:^|[;&|(!{])[ \t]*(?:[A-Za-z_]\w*=[^\s;&|()]*[ \t]+)*exec(?![^\s;&|)])")  # `exec` as a command, not the word after `bundle`
_ASSIGNED_CHAIN = _Lazy(r"(?<![^\s;&|(!])[A-Za-z_]\w*(?:\[[1-9]\d*\])?\+?=(?:[^\s;&|()]|\([^()]*\))*(?:[ \t]+\d*[<>]+&?[ \t]*[^\s;&|()<>]+)*[ \t]*(?:\|\||&&)")
_LIST_TOKEN = _Lazy(r"\|&|&&|\|\||[;&|]|[^\s;&|]+")
_OPENS = frozenset({"{", "if", "for", "while", "until", "select", "case"})
_CLOSES = frozenset({"}", "fi", "done", "esac"})
_BEFORE_COMMAND = frozenset({";", "&", "&&", "||", "|", "|&", "then", "do", "else", "elif", "!", "time", "{", "if",
                             "while", "until"})


_LIST_KEYWORDS = _OPENS | _CLOSES | {"then", "do", "else", "elif"}


def _part_status(flat: list[tuple[str, int, int]], start: int, end: int, subs: list[tuple[int, int, str]], text: str) -> bool | None:
    """What the part `flat[start:end]` of an `if` or group exits with, when its last list, the tokens after its last `;`
    or `&`, is a command of known status or ends in `&`; None otherwise."""
    if end >= len(flat) or flat[end][0] not in (";", "&"):
        return None
    if flat[end][0] == "&":
        return True  # a command in the background exits 0
    k = end
    while k > start and flat[k - 1][0] not in (";", "&"):
        k -= 1
    if k == end:
        return None
    final: list = []
    _settled(flat[k:end], subs, text, final)
    return final[0] if final and final[0] in (True, False) else None


def _if_status(marks: list[tuple[str, int]], end: int, *scan) -> bool | None:
    """What an `if` exits with when every way through it ends in the same known status: the last command of the branch
    its condition takes, or 0 when none is taken. `marks` are where each part starts in the flat list, `end` where the
    `fi` stands and `scan` what `_part_status` takes besides the part."""
    kinds = [kind for kind, _ in marks]
    if kinds[:2] != ["if", "then"] or kinds.count("else") > 1 or kinds[-1:] == ["elif"] or any(
            a == b or a in ("if", "elif") and b != "then" or a == "then" and b not in ("elif", "else") or a == "else"
            for a, b in zip(kinds, kinds[1:])):
        return None
    where = [at for _, at in marks] + [end]
    parts = [_part_status(scan[0], where[n], where[n + 1] - 1, *scan[1:]) for n in range(len(marks))]
    outcomes, taken = set(), False
    for n in range(0, len(kinds) - kinds[-1:].count("else"), 2):
        if parts[n] is False:
            continue
        outcomes.add(parts[n + 1])
        if parts[n] is True:
            taken = True
            break
    if not taken:
        outcomes.add(parts[-1] if kinds[-1] == "else" else True)
    return outcomes.pop() if len(outcomes) == 1 and outcomes <= {True, False} else None


def _skipped(masked: str, subs: list[tuple[int, int, str]] = (), text: str = "") -> list[tuple[int, int]]:
    """The spans of the pipelines that never run because a `true`, `:` or `false` before them settles an `&&` or `||`,
    as in `false && pytest` or `! true && pytest`, also inside an `if`, a loop or a `{ }` group. `subs` are the start, end
    and text of each substitution on the line, `text` the line itself. Anything it can't follow leaves nothing skipped."""
    tokens = [(found[0], found.start(), found.end()) for found in _LIST_TOKEN.finditer(masked)]
    subs = sorted(subs)
    spans = _settled(tokens, subs, text)
    if any(word in _LIST_KEYWORDS for word, _, _ in tokens):
        closes = _case_patterns(masked)[1] if "case" in masked else set()
        # Each keyword starts a list of its own; a compound's exit status, which `&&` and `||` after it read, is unknown.
        flat: list[tuple[str, int, int]] = []
        before = prev = ";"
        skip = 0
        fresh: list[bool] = []  # each group, `if` or loop open: whether it is a function's body that is a list of its own
        shapes: list = []  # the same, for an `if` or group that starts a list: its `!` count and where each of its parts starts
        maybe: list[bool] = []  # the same: whether it follows a `||` that may skip it
        bodies_cut: list = []  # the same: where a function body that an `&&` or `||` skips starts its definition
        gone: list[tuple[int, int]] = []  # the definitions skipped, with their bodies
        seen = [0, 0, -1, 0]  # the tokens of `flat` read, where its last list starts, where that list's first `&&` or `||` stands, and how many
        for n, (word, start, end) in enumerate(tokens):
            if skip:
                skip -= 1
                continue
            if word == "{" and before in _BEFORE_COMMAND and (found := _constant_group(tokens, n))[0] and (
                    n + found[0] >= len(tokens) or tokens[n + found[0]][0] in _GROUP_ENDS):  # no redirect on the group
                size, first = found
                if flat and flat[-1][0] == "time" and (len(flat) < 2 or flat[-2][0] in ("", ";", "&", "&&", "||", "|", "|&")):
                    flat.pop()  # `time` exits as the group does
                flat += tokens[first:n + size - 2]  # a group of `true`, `:` and `false` is its last command
                before, prev, skip = tokens[n + size - 3][0], tokens[n + size - 4][0], size - 1
                continue
            if word in _LIST_KEYWORDS and (before in _BEFORE_COMMAND or _opens_body(word, before, prev)):
                if word in _OPENS:
                    fresh.append(_opens_body(word, before, prev) and _starts_list(flat, before, prev))
                    nots = len(flat)
                    while nots and flat[nots - 1][0] == "!":
                        nots -= 1
                    runs = bool(flat) and flat[-1][0] in ("&&", "||") and _runs_after(flat, seen, subs, text)
                    shapes.append([len(flat) - nots, []] if word in ("if", "{") and not _opens_body(word, before, prev)
                                  and (not nots or runs or flat[nots - 1][0] in (";", "&")) else None)
                    maybe.append(bool(flat) and flat[-1][0] == "||" and not runs)
                    cut = None  # where a definition that an `&&` or `||` skips starts: its body is skipped with it
                    if _opens_body(word, before, prev) and len(flat) > 1 and before.endswith("()") and len(before) > 2 and flat[-2][0] in ("&&", "||") and (
                            _before_op(flat, len(flat) - 2, seen, subs, text) is (flat[-2][0] == "||")):
                        cut = flat[-1][1]
                    bodies_cut.append(cut)
                if flat and flat[-1][0] in ("&&", "||"):
                    flat.append(("", -1, -1))
                if flat and flat[-1][0] not in (";", "&"):
                    flat.append((";", start, end))
                if shapes and shapes[-1] and word in ("then", "elif", "else") or word in _OPENS and shapes[-1]:
                    shapes[-1][1].append((word, len(flat)))
                if word in _CLOSES:
                    shape = shapes.pop() if shapes else None
                    known = None
                    if shape and word == "fi":
                        known = _if_status(shape[1], len(flat), flat, subs, text)
                    elif shape and word == "}":
                        known = _part_status(flat, shape[1][0][1], len(flat) - 1, subs, text)
                    body = fresh.pop() if fresh else False
                    skips = maybe.pop() if maybe else False
                    if (cut := bodies_cut.pop() if bodies_cut else None) is not None and cut >= 0:
                        gone.append((cut, end))
                    if known is not None:  # an `if` or group whose every way through ends in one status exits with it
                        flat.append(("true" if known != bool(shape[0] % 2) else "false", -2 if shape[0] % 2 else -1, -1))  # -2: a negated group
                    else:
                        flat.append(("?" if skips else "f()" if body else "", -1, -1))  # a definition exits 0
            elif word in (";", "&") and (not flat or flat[-1][0] in (";", "&")):
                pass  # the `;;` that ends a case branch
            else:
                flat.append((word, start, end))
                if end - 1 in closes:  # a case pattern's `)`: its branch is a list of its own
                    flat.append((";", end, end))
                    word = ";"
            before, prev = word, before
        spans += [span for span in _settled(flat, subs, text) if span[0] >= 0] + gone
    return spans


def _before_op(flat: list[tuple[str, int, int]], end: int, seen: list[int], subs, text: str) -> bool | None:
    """What the list before the `&&` or `||` at `flat[end]` exits with, when that is the only one in its list and the
    status is known. `seen` is the reading state, as `_skipped` keeps it."""
    for k in range(min(seen[0], end + 1), len(flat)):
        word = flat[k][0]
        if word in (";", "&"):
            seen[1], seen[2], seen[3] = k + 1, -1, 0
        elif word in ("&&", "||"):
            seen[2] = k if seen[2] < 0 else seen[2]
            seen[3] += 1
    seen[0] = len(flat)
    if seen[3] != 1 or seen[1] >= seen[2] or seen[2] != end:
        return None
    final: list = []
    _settled(flat[seen[1]:seen[2]], subs, text, final)
    return final[0] if final and final[0] in (True, False) else None


def _runs_after(flat: list[tuple[str, int, int]], seen: list[int], subs, text: str) -> bool:
    """Does the `&&` or `||` that ends `flat` let what follows it run for sure?"""
    return _before_op(flat, len(flat) - 1, seen, subs, text) is (flat[-1][0] == "&&")


def _settles(text: str) -> bool:
    """May something in this text settle an `&&` or `||` after it: a `true`, `:` or `false`, an assignment, a declaration
    or a function's definition?"""
    if _CONSTANT.search(text) or "exec" in text and _EXEC_FIRST.search(text) or "()" in text or "function" in text or (
            "(" in text and ("exit" in text or "return" in text) and _SUBSHELL_END.search(text)):
        return True
    at = text.find("=")  # an assignment before `||` or `&&` starts no earlier than the word of the first `=`
    if at < 0 or text.find("&&", at) < 0 and text.find("||", at) < 0:
        return False
    return bool(_ASSIGNED_CHAIN.search(text, max(text.rfind(mark, 0, at) for mark in " \t\n;&|(!") + 1))


def _starts_list(flat: list[tuple[str, int, int]], before: str, prev: str) -> bool:
    """Does the function whose body opens now, after the head `f()`, `f ()`, `function f` or `function f()` at the end of
    `flat`, start a list of its own, so what follows its body reads the definition's exit status?"""
    head = 3 if before == "()" and len(flat) > 2 and flat[-3][0] == "function" else 2 if before == "()" or prev == "function" else 1
    return len(flat) <= head or flat[-1 - head][0] in (";", "&", "", "?")


def _constant_group(tokens: list[tuple[str, int, int]], n: int) -> tuple[int, int]:
    """How many tokens the group `{ true; }` or `{ :; ! false; }` takes from the `{` at `n`, and where its last command
    starts, with any `!` before it; (0, 0) when a command is no `true`, `:` or `false`."""
    k = n + 1
    while True:
        first = k
        while k < len(tokens) and tokens[k][0] == "!":
            k += 1
        if k + 1 >= len(tokens) or tokens[k][0] not in ("true", "false", ":") or tokens[k + 1][0] != ";":
            return 0, 0
        k += 2
        if k < len(tokens) and tokens[k][0] == "}":
            return k + 1 - n, first


_CONSTANT_STATUS = {"true": True, ":": True, "false": False}
_GROUP_ENDS = frozenset({";", "&", "&&", "||", "|", "|&", "}", "fi", "done", "esac", "then", "do", "else", "elif"})
_MAYBE = "maybe"  # a status `true` has when a redirect of its own may fail
_SPLIT = "split"  # a status the shells give differently: what an `&&` or `||` after it reads as run, skipped, or ending the shell
_ENDERS = frozenset({"exec", "exit", "logout", "return"})  # words that may end a shell


def _opens_body(word: str, before: str, prev: str) -> bool:
    """Is this `{` a function's body, after `f()`, `f ()` or `function f`?"""
    return word == "{" and (before.endswith("()") or prev == "function")


_CONSTANT_SUBSTITUTION = _Lazy(r"\s*((?:!\s*)*)(true|false|:|exit[ \t]+(\d{1,3}))\s*;?\s*")


def _assigned(spots: list[tuple[int, int]], subs: list[tuple[int, int, str]]) -> bool | str:
    """What a command of only assignments exits with, the words at `spots`: 0 when none holds a substitution, else the
    status of the last substitution, when that is one `true`, `:` or `false`, and _MAYBE when it is anything else.
    `subs` are in order."""
    k = bisect.bisect_right(subs, (spots[-1][1], 0, "")) - 1  # the last substitution that starts before the last word ends
    if k < 0 or subs[k][0] < spots[0][0]:
        return True
    found = _CONSTANT_SUBSTITUTION.fullmatch(subs[k][2])
    if not found:
        return _MAYBE
    if found[3]:
        return not int(found[3]) % 256  # `! exit 3` ends the substitution with 3, as a `!` is never applied
    return (found[2] != "false") != bool(found[1].count("!") % 2)


_REDIRECT_WORD = _Lazy(r"\d*[<>]+(?:&?[^\s<>]+)?")


def _assignments(words: list[str]) -> bool:
    """Are these words only assignments and redirects (a dup that can't fail is no word)?"""
    target = False
    for word in words:
        if target or _ASSIGN.match(word) or word.strip("\x02") == "":
            target = False
        elif _REDIRECT_WORD.fullmatch(word):
            target = word[-1] in "<>"
        else:
            return False
    return not target


_PASSING = frozenset({"time", "timeout", "gtimeout", "command", "nice", "nohup", "env", "eval"})  # wrappers that exit as what they run
_DECLARING = frozenset({"export", "declare", "typeset"})  # these exit 0 whatever a substitution in a value returns
_DECLARED = _Lazy(r"[A-Za-z_]\w*\+?(?:=(?!\().*|=\([^()]*\)?)?|[^()]*\)", re.S)  # a name, `name=value` or an array's words, as `export` takes it
_SUBSHELL = _Lazy(r"\(\s*(?P<lead>(?:[^;&|()$`\"'\\{}<>\s][^;&|()$`\"'\\{}<>]*;\s*)*)"
                       r"(?:(?P<nots>(?:!\s+)*)(?P<word>true|false|:)|(?P<end>exit|return)(?:[ \t]+(?P<n>\d{1,3}))?)(?:\s*;)?\s*\)")
_SUBSHELL_END = _Lazy(r"\((?:[^()]*;)?\s*(?:exit|return)(?![^\s;)])")  # a subshell or group that ends in `exit` or `return`
_LEAD_ENDS = _Lazy(r"(?<![^\s;!])(?:exit|return|exec|logout|kill|eval|source|\.|builtin|command|wait)(?![^\s;])")
_CONSTANT_LEAD = _Lazy(r"(?:\s*(?:!\s+)*(?:true|false|:)\s*;)*\s*")
_QUOTES = _Lazy(r"[\\'\"]")  # a quoted command word, as in `\time`, which the skeleton leaves as `xxime`
_REDIRECT_MARKS = "<>\x01\x02"
_GROUP_STOPS = _LIST_KEYWORDS | {"&&", "||", "|", "|&", "&"}  # words in a brace group that its last command's status isn't read through


def _wrapped_status(command: str) -> bool | None:
    """What a simple command exits with when it is `time`, `timeout`, `nice`, `nohup`, `env`, `eval` or `command` around
    `true`, `:` or `false`, which they pass on, or around a word they can't run, as in `timeout -k 5 true` or
    `\\time x=1 true`, which fails; None when it can't tell."""
    if re.search(r"[(`]", command):
        return None
    parts = _parts(command)
    if len(parts) != 1:
        return None
    words, crossed = parts[0], []
    i = _unwrap(words, 0, crossed)
    if not crossed or None in crossed or not {name for name in crossed if name} <= _PASSING:
        return None
    if False in crossed:
        return False
    if i >= len(words):
        return None
    status = {"true": True, ":": True, "false": False}.get(words[i], False if _EVAL_ASSIGN.match(words[i]) else None)  # bash runs `a[1]=1` after `eval`
    return status


def _group_status(words: list[str]) -> bool | None:
    """What the brace group `{ a; b; }`, the words from its `{`, exits with, when it is known: its last command's status
    when every command is a `true`, `:` or `false` with any `!` before it. Redirects after the `}` are fine; None for any
    other shape."""
    if "}" not in words:
        return None
    close = words.index("}")
    body = words[1:close - 1]
    if close < 3 or words[close - 1] != ";" or any(word in _GROUP_STOPS for word in body) \
            or any(not any(mark in word for mark in _REDIRECT_MARKS) for word in words[close + 1:]):
        return None
    commands, current = [], []
    for word in body:
        if word == ";":
            commands.append(current)
            current = []
        else:
            current.append(word)
    commands.append(current)
    if not all(commands):
        return None
    negated = [next((n for n, word in enumerate(command) if word != "!"), len(command)) for command in commands]
    if all(len(command) == n + 1 and command[n] in ("true", "false", ":") for command, n in zip(commands, negated)):
        return (commands[-1][-1] != "false") != bool(negated[-1] % 2)
    return None


@functools.lru_cache(maxsize=8)
def _defines(text: str) -> bool:
    return "()" in text or "function" in text


def _subshell_status(found: re.Match, text: str) -> bool | str:
    """What the subshell `found` exits with: its last command's status when that is a `true`, `:`, `false` or an `exit N`,
    and _SPLIT where the shells differ or an earlier command may end it first, as `return`, a bare `exit` or a call do."""
    lead = found["lead"]
    if lead and not _CONSTANT_LEAD.fullmatch(lead) and (_LEAD_ENDS.search(lead) or _defines(text)):
        return _SPLIT  # an earlier command, or a function it calls, may end the subshell with 0
    if found["word"]:
        return (found["word"] != "false") != bool(found["nots"].count("!") % 2)
    if found["n"] is None:
        return _SPLIT  # `(exit)` exits with the status before it
    code = int(found["n"]) % 256
    if found["end"] == "exit":
        return not code
    return False if code else _SPLIT  # bash refuses a `return` outside a function, and zsh ends the subshell with its status


def _known_status(words: list[str], spots: list[tuple[int, int]], text: str, simple: bool, piped: bool) -> bool | None:
    """What a command that is no `true`, `:` or `false` exits with, when it is known: a declaration (`export x=$(false)`),
    a subshell or brace group holding `true`, `:` or `false`, or ending in a command that fails, a function's definition,
    or a wrapper around one."""
    lead = 0
    while lead < len(words) and _ASSIGN.match(words[lead]):
        lead += 1
    if lead == len(words) or piped:
        return None
    first, rest = words[lead], words[lead + 1:]
    if not lead and first == "time" and rest[:1] and (rest[0] == "{" or rest[0][:1] == "("):
        return _known_status(rest, spots[1:], text, simple, piped)  # `time` exits as the group does
    if not lead and (first == "function" or _FUNCTION_NAME.fullmatch(first)
                     or rest[:1] and first not in _BEFORE_COMMAND | _LIST_KEYWORDS and re.fullmatch(r"\(x*\)", rest[0])):
        return True  # a definition exits 0 whatever its body does
    if not simple:
        return None if first != "{" or lead else _group_status(words)
    if first in _DECLARING:
        return True if text and all(any(mark in word for mark in _REDIRECT_MARKS) or _DECLARED.fullmatch(text, *spot)
                                    for word, spot in zip(rest, spots[lead + 1:])) else None
    if first[:1] == "(":
        if any(not any(mark in word for mark in _REDIRECT_MARKS) for word in rest):
            return None
        found = _SUBSHELL.fullmatch(text, spots[lead][0], spots[lead][1]) if text else None
        if not found:
            return None
        return _subshell_status(found, text)
    if text and (_base(first) in _PASSING or _QUOTES.search(text, *spots[lead])):
        return _wrapped_status(text[spots[lead][0]:spots[-1][1]])
    return None


@functools.lru_cache(maxsize=8)
def _pipefail(text: str) -> bool:
    return "pipefail" in text.lower().replace("_", "")


def _last_list(tokens: list[tuple[str, int, int]]) -> int:
    """Where the last list of the tokens starts: the index of the last `;` or `&` that a command follows."""
    return max((n for n, token in enumerate(tokens[:-1]) if token[0] in (";", "&")), default=-1)


def _settled(tokens: list[tuple[str, int, int]], subs: list[tuple[int, int, str]] = (), text: str = "",
             final: list | None = None) -> list[tuple[int, int]]:
    """`_skipped` on one list of tokens, each its text, start and end. Into `final` goes what the list exits with."""
    spans: list[tuple[int, int]] = []
    status = op = last = None  # what the list so far exits with, when it is known, and the operator before this pipeline
    k = 0
    while k < len(tokens):
        depth, j, words, spots, simple, plain, before, prev, piped, tail = 0, k, [], [], True, True, ";", ";", False, 0
        while j < len(tokens) and not (depth == 0 and tokens[j][0] in (";", "&", "&&", "||")):
            word = tokens[j][0]
            if word in _OPENS and (before in _BEFORE_COMMAND or _opens_body(word, before, prev)):
                depth += 1
            elif before in _BEFORE_COMMAND and word in _CLOSES:
                depth -= 1
            if depth < 0:
                return []
            plain = plain and depth == 0 and word != "}" and word not in _CLOSES  # no group, `if` or loop: only a pipeline
            simple = simple and plain and word not in ("|", "|&")
            if depth == 0 and word in ("|", "|&"):
                piped, tail = True, len(words) + 1  # the last stage of a pipeline, which gives its status, starts here
            words.append(word)
            spots.append((tokens[j][1], tokens[j][2]))
            before, prev, j = word, before, j + 1
        if depth or not words:
            return []
        negated = 0
        while negated < len(words) and words[negated] == "!":
            negated += 1
        first = next((word for word in words[negated:] if not _ASSIGN.match(word)), "")
        value = _CONSTANT_STATUS.get(first) if simple else None
        if value is None and simple and first == "exec" and all(
                any(mark in word for mark in "<>\x01") or not word.strip("\x02") for word in words[words.index(first) + 1:]):
            value = True  # `exec 3>&-` exits 0, and a redirect that may fail makes it `_MAYBE` below
        if value is None and simple and negated < len(words) and _ASSIGN.match(words[negated]) and _assignments(words[negated:]):
            value = _assigned(spots[negated:], subs)
        elif value is None and negated < len(words):
            value = _known_status(words[negated:], spots[negated:], text, simple, piped)
        if value is None and piped and tail > negated and len(words) - tail <= 16:  # a pipeline exits with its last command
            last_stage: list = []
            _settled(tokens[k + tail:j], subs, text, last_stage)
            value = last_stage[0] if last_stage and last_stage[0] in (True, False, _MAYBE, _SPLIT) else None
            if value is not False and value is not None and _pipefail(text):
                value = _SPLIT  # `pipefail` makes a failing early stage fail the pipeline
        if value and value is not _SPLIT and any(mark in word for word in words[tail:] for mark in "<>\x01"):
            value = _MAYBE  # a redirect that fails makes `true` exit 1
        if value is not None and value is not _SPLIT and negated % 2:
            value = not value
        if status is _SPLIT and op in ("&&", "||"):
            if _ENDERS.intersection(words):
                status = None  # it may end the shell in one of them
            elif _changes_state(words):
                spans.append((tokens[k][1], tokens[-1][2]))  # one shell makes the change, so what follows can't be read
                break
            else:
                spans.append((tokens[k][1], tokens[j - 1][2]))
        elif op == "&&" and status is False or op == "||" and status is True:
            spans.append((tokens[k][1], tokens[j - 1][2]))
        elif op is None or op == "&&" and status is True or op == "||" and status is False:
            status = value
        else:  # the pipeline runs only when the list so far exits as `op` needs
            if ended := op == "||" and status is _MAYBE and _ENDERS.intersection(words):
                last = _last_list(tokens) if last is None else last
            if op == "||" and status is _MAYBE and (not ended or ended == {"exec"} and j > last):
                spans.append((tokens[k][1], tokens[j - 1][2]))  # it runs only if a redirect failed: read it as skipped
            else:
                status = (value if value is (op == "||") else None)
        op = tokens[j][0] if j < len(tokens) else None
        if op in (";", "&"):
            status = op = None
        k = j + 1
    if final is not None:
        final.append(status)
    return spans


_STATE_WORDS = frozenset({"alias", "unalias", "hash"})


def _changes_state(words: list[str]) -> bool:
    """Does this pipeline change what a later command reads: an alias, a hash or a function's definition?"""
    return bool(_STATE_WORDS.intersection(words)) or any(word.endswith("()") or word == "function" for word in words)


def _out_of_order(words: list[str]) -> bool:
    """Read in order, is an `if` or a loop's part out of place: a `then`, `elif`, `else`, `fi`, `do` or `done` where no
    `if` or loop open before it takes one, as in `if a; else b; fi`?"""
    stack: list[str] = []  # each `if` or loop still open, by the part it takes next
    takes = {"then": ("if",), "elif": ("then",), "else": ("then",), "fi": ("then", "else"), "do": ("loop",), "done": ("do",),
             "esac": ("case",)}
    for word in words:
        if word in ("if", "case"):
            stack.append(word)
        elif word in ("for", "while", "until", "select"):
            stack.append("loop")
        elif word in takes:
            if not stack or stack[-1] not in takes[word]:
                return True
            stack.pop()
            if word in ("then", "elif", "else", "do"):
                stack.append({"elif": "if"}.get(word, word))
    return False


_FUNCTION_NAME = _Lazy(r"[^\s;&|()<>]+\(\)")


def _subshells(masked: str, line: str, groups: list[tuple[int, int]] | None = None
               ) -> tuple[list[tuple[int, int]], ...] | None:
    """The spans of the commands that run in a subshell of their own though no parentheses say so, a command or group
    before `|`, `|&` or `&`; then the spans of the bodies of the functions no later command calls by
    name, which run nothing; then the spans of each body from its first `return` on, which run nothing either; then the
    bodies that only a lone call in a subshell reaches. `groups` are the spans of the groups and substitutions on the line.
    None for a shape this doesn't follow, such as `always`."""
    tokens = list(_LIST_TOKEN.finditer(masked))
    spans: list[tuple[int, int]] = []
    stack: list[list] = [[None, None, 0, None, None, None, None]]  # each open group's closer, function name, start, pipeline start, first `return`, last stage's start, list start
    bodies = []  # each function's name, body span
    body_frames: list[list] = []  # the frames of the function bodies open
    cuts: list[tuple[int, int]] = []  # each body's span from its first `return` on
    tails: list[tuple[int, int]] = []  # each pipeline's last stage, a subshell in bash though not in zsh
    calls = []  # each word in command position: where it starts, the word
    before, name, end, named, simple, last_call = ";", None, 0, False, None, None
    marks = pattern_closes = pattern_words = ()  # where a case pattern's words and its `)` stand
    if "case" in masked:
        pattern_words, pattern_closes = _case_patterns(masked)
        marks = sorted(pattern_words | pattern_closes)
    cases, in_pattern = 0, False  # the `case` statements open, and whether the last word read was a pattern's
    ending: list | None = None  # an `exit` or `exec` outside a function body: its start, word, whether an argument came
    ended: list[int] = []  # where an `exit` or `exec` may end the shell: a call from there on runs no body
    for token in tokens:
        word, frame = token[0], stack[-1]
        if ending is not None:
            if word in (";", "&", "|", "|&", "&&", "||"):
                if word in (";", "&&", "||") and (ending[1] != "exec" or ending[2]):
                    ended.append(ending[0])
                ending = None
            else:
                ending[2] = True  # a bare `exec` keeps the shell
        if word == "always" or word.endswith("()") and word != "()" and not _FUNCTION_NAME.fullmatch(word):
            return None
        if marks:
            at = bisect.bisect_left(marks, token.start())
            inside = [mark for mark in marks[at:at + 2] if mark < token.end()]
            if inside or in_pattern and word == "|":  # a case pattern is no command
                shut = [mark for mark in inside if mark in pattern_closes]
                if not cases or shut and shut[0] != token.end() - 1:
                    return None
                if shut:
                    before, in_pattern, frame[3] = ";", False, None  # the branch's commands follow
                else:
                    before, in_pattern = "in", True
                end = token.end()
                continue
            in_pattern = False
        at_command = before in _BEFORE_COMMAND or name is not None
        if word == "()":  # `f ()`: the word before names the function
            if name is not None:  # `function f ()`
                pass
            elif not calls or calls[-1][0] + len(calls[-1][1]) > token.start() or before != calls[-1][1]:
                return None
            else:
                name = calls.pop()[1]
        elif named:  # the name after `function`
            name, named = word.removesuffix("()"), False
        elif word in (";", "&", "&&", "||", "|", "|&"):
            if simple is not None:  # one simple command as a body, which bash refuses, so it never runs
                bodies.append((None, simple[1], end))
                simple = None
            if word in ("&", "|", "|&") and frame[3] is not None:
                spans.append((frame[3], end))
            if word == "&" and frame[6] is not None :
                spans.append((frame[6], end))  # bash runs the whole `a && b &` list in a subshell
            if word not in ("&&", "||"):
                frame[6] = None
            if word in ("|", "|&"):
                frame[5] = True  # the next stage may be the last
            elif frame[5] is not None:
                if frame[5] is not True:
                    tails.append((frame[5], end))
                frame[5] = None
            if name is None:
                frame[3] = None
            elif word != ";":
                return None
        elif simple is not None:
            pass
        elif at_command and word in ("}", "fi", "done", "esac") and name is None:
            closes, body_of, opens, _, cut, tail, _ = stack.pop() if len(stack) > 1 else (None, None, 0, None, None, None, None)
            if closes != word:
                return None
            cases -= word == "esac"
            if body_of is not None:
                bodies.append((body_of, opens, token.end()))
                body_frames.pop()
                if cut is not None:
                    cuts.append((cut, token.start()))
            if tail is not None and tail is not True:
                tails.append((tail, token.start()))
        elif at_command and word in ("then", "do", "else", "elif"):
            frame[3] = frame[5] = None
        else:
            if frame[3] is None:
                frame[3] = token.start()
            if frame[6] is None:
                frame[6] = token.start()
            if frame[5] is True:
                frame[5] = token.start()
            if word == "return" and at_command and body_frames and body_frames[-1][4] is None:
                body_frames[-1][4] = token.start()  # it ends the function, not the shell
            if word == "{" and at_command or at_command and word in ("if", "for", "while", "until", "select", "case"):
                stack.append([{"{": "}", "if": "fi", "case": "esac"}.get(word, "done"), name, token.start(), None, None, None, None])
                if name is not None:
                    body_frames.append(stack[-1])
                cases += word == "case"
                name = None
            elif name is not None:  # a body in parentheses, or one simple command as zsh takes it
                if word.startswith("(") and word.endswith(")"):
                    bodies.append((name, token.start(), token.end()))
                else:
                    simple = (name, token.start())
                name = None
            elif at_command and _FUNCTION_NAME.fullmatch(word) and "=" not in word:
                name = word[:-2]
            elif at_command and word == "function":
                named = True
            elif at_command and word not in _BEFORE_COMMAND:
                calls.append((token.start(), word))
                if word in ("exit", "logout", "return", "exec") and not body_frames and name is None and before not in (
                        "&", "|", "|&", "!", "time"):
                    ending = [token.start(), word, False]
                if _ASSIGN.match(word) and "=" in word:
                    word = ";"  # the word after an assignment stands in command position
        before, end = word, token.end()
    if simple is not None:
        bodies.append((None, simple[1], end))
    if len(stack) > 1 or name is not None or named:
        return None
    if stack[0][5] is not None and stack[0][5] is not True:
        tails.append((stack[0][5], end))
    # one in a group that runs in a subshell of its own, as in `{ exit; } &`, ends only that
    merged_spans: list[list[int]] = []
    for start, stop in sorted(spans):
        if merged_spans and start <= merged_spans[-1][1]:
            merged_spans[-1][1] = max(merged_spans[-1][1], stop)
        else:
            merged_spans.append([start, stop])
    dead_from = float("inf")
    for at in sorted(ended):  # the first end no subshell holds
        k = bisect.bisect_right(merged_spans, [at, float("inf")]) - 1
        if k < 0 or not at < merged_spans[k][1]:
            dead_from = at
            break
    pattern_spans = [(at, _CASE_TOKEN.match(masked, at).end()) for at in sorted(pattern_words)]
    idle, alone, split = _idle_bodies(bodies, line, pattern_closes, spans, groups or [], sorted(pattern_spans + cuts), dead_from, tails)
    return spans, idle, cuts, alone, split


# A word where a function may be called: after a separator, `$(`, a backtick, `{`, `!`, a keyword and any assignments.
_CALL_LEAD = r"(?:[ \t]*(?:!|time|then|do|else|elif|if|while|until|(?:builtin[ \t]+)?eval(?:[ \t]+--)?|[A-Za-z_]\w*=[^\s;&|()]*)(?=[ \t]))*"
_CALL_WORD = _CALL_LEAD + r"[ \t]*([^\s;&|()<>`$\"'{}=!]+)(?=$|[\s;&|)`<>])(?![ \t]*\()"
_CALL = _Lazy(r"(?:^|[;&|(`]|(?<![^\s;&|(`])\{)" + _CALL_WORD)


_CASE_CALL = _Lazy(_CALL_WORD)  # the same, after a case pattern's `)`
_CODE_MARKS = _Lazy(r"""(?P<name>(?<![^\s;&|(`{])(?:"[A-Za-z_][\w.-]*"|'[A-Za-z_][\w.-]*'|\\[A-Za-z_])(?=[\s;&|)`<>]|$))"""
                         r"""|\\.|'[^']*'?|\$'(?:[^'\\]|\\.)*'?|[$<>]?\(|\)|`|"|(?<![^ \t;&|(])#""", re.S)  # a name may be quoted
_RESERVED = frozenset({"time", "then", "do", "else", "elif", "if", "while", "until"})
_QUOTED_MARKS = _Lazy(r"""\\.|"|\$\(|`""", re.S)


def _call_text(line: str) -> str:
    """The line with single-quoted text, double-quoted text outside its substitutions and comments blanked to `x`, so a
    name in them is no call."""
    out, stack, i = list(line), [], 0
    while i < len(line):
        quoted = bool(stack) and stack[-1] == '"'
        found = (_QUOTED_MARKS if quoted else _CODE_MARKS).search(line, i)
        end = found.start() if found else len(line)
        if quoted:
            out[i:end] = "x" * (end - i)
        if not found:
            break
        mark, i = found[0], found.end()
        if not quoted and found["name"] and mark.strip("\\'\"") in _RESERVED:  # a quoted `time` is a program, no keyword
            out[found.start():i] = "x" * len(mark)
        elif not quoted and found["name"]:  # `"f"`, `'f'` and `\f` call the function f
            out[found.start()] = " "
            if mark[0] != "\\":
                out[i - 1] = " "
        elif mark[0] == "\\" or not quoted and (mark[0] == "'" or mark.startswith("$'")):
            out[found.start():i] = "x" * len(mark)
        elif mark == "#":
            out[found.start():] = "x" * (len(line) - found.start())
            break
        elif mark in (")", "`", '"') and stack and stack[-1] == (")" if mark == ")" else mark):
            stack.pop()
        elif mark != ")":
            stack.append(mark if mark in ("`", '"') else ")")
    return "".join(out)


_BODY_ENDERS = _Lazy("exec|exit|logout")  # what in a body may end the shell that calls it
_DEFINED_NAME = _Lazy(r"(?<![^\s;&|(){}`])(?:function[ \t]+([^\s;&|()<>{}]+)|([^\s;&|()<>{}=$`]+)[ \t]*\(\))")
_AMPERSAND_REDIRECT = _Lazy(r"\d*[<>]&(?:\d+|-)?|&>>?")


def _idle_bodies(bodies: list, line: str, pattern_closes=(), shells: list | None = None, groups: list | None = None,
                 dead: list | None = None, dead_from=float("inf"), tails: list | None = None
                 ) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """The spans of the bodies no call reaches, then the spans of the bodies only a lone call in a subshell reaches, as in
    `(f)` or `f | cat`. A call outside every body reaches the last body of its name defined before it, in a subshell that
    holds the call too, and a call in a body that runs reaches the last body of its name the first call could see. A body
    defined in the last stage of a pipeline is out of reach of a call after the stage, as bash has it; `tails` are those stages."""
    if not bodies:
        return [], [], False
    text = _call_text(line)
    after_patterns = (_CASE_CALL.match(text, close + 1) for close in pattern_closes)
    dead = dead or []  # case pattern words and what follows a `return`, which call nothing
    merged: list[list[int]] = []
    for start, end in sorted(dead):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    def alive(at: int) -> bool:
        k = bisect.bisect_right(merged, [at, len(line) + 1]) - 1
        return at < dead_from and (k < 0 or not merged[k][0] <= at < merged[k][1])

    only = set(tails or []) - set(shells or [])  # a pipeline's last stage, which bash runs in a subshell and zsh does not
    scopes = sorted(set(shells or []) | set(groups or []) | only, key=lambda span: (span[0], -span[1]))  # laminar, outer first
    last_stages = {n for n, span in enumerate(scopes) if span in only}
    muddled: set[str] = set()  # names a last stage defined: zsh runs it in the shell, so a call after it may reach it
    stage_names: dict[int, set[str]] = {}
    events = sorted([(opens, 0, n) for n, (_, opens, _) in enumerate(bodies)]
                    + [(close, 1, n) for n, (_, _, close) in enumerate(bodies)]
                    + [(found.start(1), 2, found[1]) for found in (*_CALL.finditer(text), *filter(None, after_patterns))
                       if alive(found.start(1))]
                    + [(start, -1, n) for n, (start, _) in enumerate(scopes)] + [(end, 5, n) for n, (_, end) in enumerate(scopes)])
    grouped = sorted(groups or [])  # the groups and substitutions that hold a function definition
    grouped = [span for span in grouped if "()" in text[span[0]:span[1]] or "function" in text[span[0]:span[1]]]
    names: dict[int, set[str]] = {}

    def own_names(k: int) -> set[str]:
        if k not in names:
            names[k] = {a or b for a, b in _DEFINED_NAME.findall(text, *grouped[k])}
        return names[k]

    defined: dict = {}  # each name's bodies so far with the subshell each was defined in, None for the shell itself
    history: dict[str, list[tuple[int, int, int | None]]] = {}  # the same, by where each closes
    inside: dict[int, list[str]] = {}  # the calls in each body
    open_bodies: list[int] = []
    open_scopes: list[int] = []  # the subshells open at this point, outer first
    nested: dict[int, list[int]] = {}  # the functions each body defines
    ran: set[tuple[int, int | None]] = set()  # the bodies a call outside every body has reached, by subshell
    lone: dict[int, bool] = {}  # whether a subshell holds nothing but one simple command
    shut: list[int] = []  # where each body closes, in order
    live, reached, seen, todo = set(), set(), set(), []

    scanned: dict[int, tuple[bool, set[str]]] = {}  # per body: an ender word, the names it calls
    called: dict[int, tuple[int, bool]] = {}  # per body: whether it called a defined name, by how many names were defined then
    verdicts: dict[str, tuple[tuple[int, int], bool]] = {}  # per name, whether its bodies could end the shell, by what was defined then

    def scan(n: int) -> tuple[bool, set[str]]:
        if n not in scanned:
            scanned[n] = (bool(_BODY_ENDERS.search(text, bodies[n][1], bodies[n][2])),
                          {found[1] for found in _CALL.finditer(text, bodies[n][1] + 1, bodies[n][2])})
        return scanned[n]

    def _CALL_IN_BODY(n: int) -> bool:  # does the body call a function defined on the line?
        size, hit = called.get(n, (-1, False))
        if not hit and size != len(history):
            hit = any(name in history for name in scan(n)[1])
            called[n] = (len(history), hit)
        return hit

    def may_split(name: str) -> bool:  # does a body of the name end the shell or call a function?
        key, bodied = (len(history[name]), len(history)), verdicts.get(name)
        if not bodied or bodied[0] != key:
            bodied = verdicts[name] = (key, any(scan(n)[0] or _CALL_IN_BODY(n) for _, n, _ in history[name]))
        return bodied[1]
    split_hit = False  # whether a call of a name defined in a last stage follows, whose body may end the shell
    for at, kind, what in events:
        scope = open_scopes[-1] if open_scopes else None
        if kind == -1:
            open_scopes.append(what)
        elif kind == 5:
            if what in open_scopes:
                open_scopes.remove(what)
            muddled |= stage_names.get(what, set())
        elif kind == 0:
            open_bodies.append(what)
        elif kind == 1:
            shut.append(at)
            if open_bodies and open_bodies[-1] == what:
                open_bodies.pop()
            if bodies[what][0] is not None:
                if open_bodies:
                    nested.setdefault(open_bodies[-1], []).append(what)  # defined once the body around it runs
                else:
                    defined.setdefault(bodies[what][0], []).append((what, scope))
                history.setdefault(bodies[what][0], []).append((at, what, scope))
                if scope in last_stages:
                    stage_names.setdefault(scope, set()).add(bodies[what][0])
        elif open_bodies:
            inside.setdefault(open_bodies[-1], []).append(what)
        elif grouped and (k := bisect.bisect_right(grouped, (at, len(line))) - 1) >= 0 and at < grouped[k][1] and what in own_names(k):
            continue  # a group that defines the name itself reads its own calls
        else:
            if what in muddled and what in history and may_split(what):
                split_hit = True  # a body that may end the shell runs in one shell only
            entries = defined.get(what)
            while entries and entries[-1][1] is not None and scopes[entries[-1][1]][1] <= at:
                entries.pop()  # defined in a subshell that has ended
            if entries and what not in muddled:
                if nested and (entries[-1][0], scope) not in ran:
                    ran.add((entries[-1][0], scope))
                    for m in nested.get(entries[-1][0], ()):
                        defined.setdefault(bodies[m][0], []).append((m, scope))
                if scope is not None and scope not in lone:
                    start, end = scopes[scope]
                    lone[scope] = (start, end) not in only and not re.search(r"[;&|()`{}\n]", _AMPERSAND_REDIRECT.sub("", text[start:end]))
                alone = scope is not None and lone[scope]
                if (entries[-1][0], len(shut), scope, alone) not in seen:
                    seen.add((entries[-1][0], len(shut), scope, alone))  # calls between the same two closes find the same bodies
                    todo.append((entries[-1][0], len(shut), scope, alone))
    budget, latest = 4096, len(bodies) + 1
    while todo:
        n, when, scope, alone = todo.pop()
        if budget < 0 and (when != latest or scope is not None or alone):  # too many to follow: each body a live
            if (n, latest, None, False) in seen:  # body names runs, at its latest, in the shell itself
                continue
            seen.add((n, latest, None, False))
            when, scope, alone = latest, None, False
        live.add(n)
        if not alone:
            reached.add(n)
        for name in inside.get(n, ()):
            budget -= 1
            past = history.get(name, ())
            # the body of that name defined when the outer call ran: past entries closed among the first `when` closes
            k = len(past) - 1 if when == latest else bisect.bisect_right(past, (shut[when - 1], len(bodies))) - 1 if when else -1
            while k >= 0 and past[k][2] is not None and not (
                    scope is not None and scopes[past[k][2]][0] <= scopes[scope][0] and scopes[scope][1] <= scopes[past[k][2]][1]):
                k = -1 if past[k][2] in last_stages else k - 1  # defined in a subshell the call is not in, or zsh may reach it
                budget -= 1
            if k >= 0 and (past[k][1], when, scope, False) not in seen:
                seen.add((past[k][1], when, scope, False))
                todo.append((past[k][1], when, scope, False))
    return ([(opens, close) for n, (_, opens, close) in enumerate(bodies) if n not in live],
            [(opens, close) for n, (_, opens, close) in enumerate(bodies) if n in live and n not in reached], split_hit)


_INNER_WORTH = _Lazy(r"[;&|{}!=<>()]|(?<![\w-])(?:if|for|while|until|select|case|then|do|else|elif|fi|done|esac|function)(?![\w-])")


def _refused_inside(line: str, skeleton: str, spans: list[tuple[int, int]], depth: int, late: list | None = None) -> bool:
    """Does the shell refuse what a group or a substitution holds, as in `(do); pytest` or `x=$(a && && b)`, down to
    `_NESTING` groups deep? An array's words and a case pattern in parentheses are no group."""
    case = "case" in skeleton and re.search(r"\bcase\b", skeleton)
    for start, end in spans:
        inner = line[start:end]
        if not _INNER_WORTH.search(inner) or line[start - 2:start - 1] == "=" or _cases(inner):
            if ";;&" in inner and (inner_skeleton := _skeleton(inner)) and ";;&" in inner_skeleton and "case" in inner_skeleton:
                return True  # zsh and bash 3.2 refuse `;;&`
            if "}" in inner and _cases(inner) and isinstance(inner_skeleton := _skeleton(inner), str) and inner_skeleton.count("}") > inner_skeleton.count("{") and _unclosed_braces(inner_skeleton):
                return True  # a `}` with no `{` in the group, whatever its case patterns do to where the group ends
            continue  # a case pattern's `)` may close the group early, so a group with a case in it is read as it is
        if case and line[start - 2:start - 1] not in ("$", "<", ">"):
            before = skeleton[max(0, start - 65):start - 1].rstrip(" \t")
            if before.endswith((";;", ";&")) or before.endswith("in") and before[-3:-2] in ("", " ", "\t", ";", "&", "|", "(", ")"):
                continue
        nested: list[tuple[int, int]] = []
        inner_skeleton = _skeleton(inner, nested)
        if inner_skeleton is False:
            continue
        if inner_skeleton is None or _refused(inner_skeleton, inner) or nested and depth < _NESTING and _refused_inside(
                inner, inner_skeleton, nested, depth + 1):
            if late is not None and line[start - 1] == "`":  # the shells parse backticks only as they run them
                late.append(start)
                continue
            return True
    return False


def _inner_skips(line: str, spans: list[tuple[int, int]], depth: int) -> list[tuple[int, int]]:
    """`_skipped` inside each group and substitution on the line, down to `_NESTING` groups deep, as in
    `(false && pytest)`, with each span placed on the whole line."""
    found: list[tuple[int, int]] = []
    for start, end in spans:
        inner = line[start:end]
        if not ("&&" in inner or "||" in inner) or not _settles(inner):
            continue
        nested: list[tuple[int, int]] = []
        inner_skeleton = _skeleton(inner, nested)
        if not inner_skeleton:
            continue
        found += [(start + a, start + b) for a, b in _skipped(_masked(inner_skeleton), [(a, b, inner[a:b]) for a, b in nested], inner)]
        if nested and depth < _NESTING:
            found += [(start + a, start + b) for a, b in _inner_skips(inner, nested, depth + 1)]
    return found


def _array_spans(line: str, skeleton: str) -> list[tuple[int, int]]:
    """The spans of the substitutions an array's words hold, as in `x=( $(a) )`, which `_skeleton` leaves out."""
    spans: list[tuple[int, int]] = []
    for array in re.finditer(r"=\(", skeleton):
        end, at = _array_end(line, array.end() - 1), array.end()
        while found := _ARRAY_SUBSTITUTION.search(line, at, end):
            at = found.end()
            if found["at"]:
                at = _substitution_end(line, found.start("at"))
                spans.append((found.end("at"), at - 1))
    return spans


_SHELL_ENDERS = _Lazy("exec|exit|logout|return")


_NEGATED_DEFINITION = _Lazy(r"(?<![^\s;&|(`{])![ \t]+(?:function[ \t]+[^\s;&|()<>{}]+|[^\s;&|()<>{}=]+[ \t]*\(\))")
_BRACE_IN_PARAMETER = _Lazy(r"\$\{[^}$]*\{")
def _alone_in_stage(skeleton: str, at: int) -> bool:
    """Is the command at `at` followed by a `|` or a lone `&`, so that it runs in a job of its own and stops that job only?"""
    end = re.compile(r"[;&|]").search(skeleton, at)
    if not end:
        return False
    after = skeleton[end.start():end.start() + 2]
    return after[:1] == "|" and after != "||" or after[:1] == "&" and after != "&&"


_EVAL_SUBSCRIPT = _Lazy(r"(?<![^\s;&|(`{])eval[ \t]+(?:[A-Za-z_]\w*\+?=[^\s;&|()]*[ \t]+)*[A-Za-z_]\w*\[[^\]\s]*\]\+?=")
# A declaration whose name is no identifier: it starts with a quote and holds a blank, or has a `-` in it.
_BAD_DECLARED = _Lazy(r"""(?<![^\s;&|(`{])(?:export|declare|typeset)[ \t]+"""
                           r"""(?:'[^'= \t.-]*[ \t.-][^'=]*'|"[^"=$ \t.-]*[ \t.-][^"=$]*"|[A-Za-z_]\w*-[^\s;&|()<>=]*(?![^\s;&|()<>]))""")


def _arith_number(word: str) -> bool:
    """Is this a number all three shells read: decimal, octal, hex, or `base#digits` with a base up to 36?"""
    if _ARITH_NUMBER.fullmatch(word):
        return True
    based = _ARITH_BASED.fullmatch(word)
    return bool(based and 2 <= int(based[1]) <= 36 and all(int(digit, 36) < int(based[1]) for digit in based[2]))


def _arith_error(expr: str) -> bool:
    """Does the arithmetic `expr` of a `$((...))` fail in some shell: a divisor that is a literal 0, a dangling operator, an
    operand after an operand, a number one shell refuses (`08`, `1.5`, `1x`), an assignment to a non-name, or an unbalanced
    parenthesis? An expression it can't read, as one with a quote or a `[`, is not an error."""
    pos, operand, depth, ternary, named, seen = 0, True, 0, 0, False, False
    while match := _ARITH_TOKEN.match(expr, pos):
        number, name, variable, operator = match.groups()
        pos, seen = match.end(), True
        if number or name or variable:
            if operand is False or number and not _arith_number(number):
                return True
            operand, named = False, not number
        elif operator == "(":
            if not operand:
                return True
            depth += 1
        elif operator == ")":
            if operand or not depth:
                return True
            depth, named = depth - 1, False
        elif operand:
            if operator not in ("+", "-", "!", "~", "++", "--"):
                return True
        elif operator in ("++", "--"):
            if not named:
                return True
        elif operator in ("!", "~"):
            return True
        elif operator in ("?", ":"):
            if operator == ":" and not ternary:
                return True
            ternary += 1 if operator == "?" else -1
            operand = True
        else:
            if operator.endswith("=") and operator not in ("==", "!=", "<=", ">=") and not named:
                return True
            operand = True
            if operator in ("/", "%", "/=", "%=", "**"):
                later, parens = pos, 0
                while ahead := _ARITH_TOKEN.match(expr, later):
                    later = ahead.end()
                    if ahead[4] == "(":
                        parens += 1
                    elif ahead[4] == "-" and operator == "**":
                        return True  # a negative exponent, which bash refuses
                    elif (ahead[2] or ahead[3]) and operator != "**" and not parens:
                        return True  # a variable divisor may be 0, which the reader can't tell
                    elif ahead[4] not in ("+", "-"):
                        after = _ARITH_TOKEN.match(expr, later)
                        if ahead[1] and _ARITH_ZERO.fullmatch(ahead[1]) and operator != "**" and (
                                not parens or after and after[4] == ")"):
                            return True
                        break
            named = False
    if expr[pos:].strip()[:1] == ".":
        return True
    return not expr[pos:].strip() and seen and (operand or bool(depth) or bool(ternary))


_LAST_STAGE_END = _Lazy(r"(?<![|&])\|&?[ \t]*(?:\{[ \t]*)?(?:exit|logout|return|exec)(?![^\s;&|)}])")


def _ends_word(text: str) -> bool:
    return "exit" in text or "exec" in text or "return" in text or "logout" in text


def _pipeline_start(masked: str, at: int) -> int:
    """Where the pipeline that holds `masked[at]` starts: past the last `;`, `&`, `&&`, `||` or newline outside the groups
    that close before `at`, or past the `(` or `{` that opens around it."""
    depth = 0
    for k in range(at, 0, -1):
        char = masked[k - 1]
        if char in ")}":
            depth += 1
        elif char in "({":
            if not depth:
                return k
            depth -= 1
        elif not depth and (char in ";&\n" or char == "|" and masked[k - 2:k - 1] == "|"):
            return k
    return 0


def _exits_stage(line: str, spans: list[tuple[int, int]], depth: int) -> list[tuple[int, int]]:
    """The pipelines in the groups and substitutions of the line whose last stage is an `exit`, as in `(pytest | exit)`, which
    zsh runs in the shell without waiting for the stages before it, with each span placed on the whole line."""
    found: list[tuple[int, int]] = []
    for start, end in spans:
        inner = line[start:end]
        if "|" not in inner or not _ends_word(inner) or not _LAST_STAGE_END.search(inner):
            continue
        nested: list[tuple[int, int]] = []
        skeleton = _skeleton(inner, nested)
        if not skeleton:
            continue
        stop = len(inner) - (inner[-1] in ")`")
        for stage in _LAST_STAGE_END.finditer(skeleton):
            if not _alone_in_stage(skeleton, stage.end()):
                found.append((start + _pipeline_start(_masked(skeleton), stage.start()), start + stop))
                break  # the first one ends the group
        if nested and depth < _NESTING:
            found += [(start + a, start + b) for a, b in _exits_stage(inner, nested, depth + 1)]
    return found


def _group_wraps(line: str, groups: list[tuple[int, int]], depth: int) -> list[tuple[int, int]]:
    """The spans of the commands in the groups and substitutions of the line that run in a subshell of their own though no
    parentheses say so (`exec true | cat` in `( exec true | cat; pytest )`), down to `_NESTING` groups deep, each span
    placed on the whole line."""
    found: list[tuple[int, int]] = []
    for start, end in groups:
        inner = line[start:end]
        if not _SHELL_ENDERS.search(inner) or "|" not in inner and "&" not in inner:
            continue
        nested: list[tuple[int, int]] = []
        skeleton = _skeleton(inner, nested)
        if not skeleton or _refused(skeleton, inner):
            continue
        nested = [span for span in nested if inner[span[0] - 2:span[0]] != "=("]
        if read := _subshells(_masked(skeleton), inner, nested):
            found += [(start + a, start + b) for a, b in read[0]]
        if nested and depth < _NESTING:
            found += [(start + a, start + b) for a, b in _group_wraps(inner, nested, depth + 1)]
    return found


def _quoted_at(line: str, ats: list[int]) -> list[bool]:
    """For each position in `ats`, ascending: is it inside single quotes, or after a backslash, where no expansion runs?"""
    out: list[bool] = []
    single = escaped = double = False
    k = 0
    for at in ats:
        for char in line[k:at]:
            if escaped:
                escaped = False
            elif single:
                single = char != "'"
            elif char == "\\":
                escaped = True
            elif char == "'" and not double:
                single = True
            elif char == '"':
                double = not double
        k = at
        out.append(single or escaped)
    return out


_WORDS = _Lazy(r"[^\s;&|(){}<>`$\"']+")


def _unrefused(command: str) -> str | None:
    """None when the shell refuses the whole one-line command, else the command with each simple command blanked whose
    own redirect dups a descriptor above 2 that is not open yet: Claude Code's shell starts with 0, 1 and 2 open, so
    that one command fails and the rest still run. A pipeline a `true`, `:` or `false` before it skips is blanked too,
    also inside a group or a substitution, and where a `set -n` or an `exec` may end a command that runs in a subshell of its own, such
    as one before `|` or `&`, that command is put in parentheses. Anything it can't judge comes back as it was."""
    line = command.rstrip("\n\r")
    if len(line) > _JUDGE_LIMIT or "\n" in line or "\r" in line or "[[" in line:
        return command
    broken: list[int] = []  # where a `$((...))` the shells fail on stands
    if "((" in line and _ARITHMETIC.search(line):  # arithmetic runs no command: `x=$((pytest))` reads a variable

        def blank(found: re.Match) -> str:
            if found[1] == "$" and _arith_error(found[2][2:-2]):
                broken.append(found.start())
            return found[1] + ("0" if found[1] == "$" else "x") * len(found[2])
        line = _ARITHMETIC.sub(blank, line)
        command = line + command[len(line):]
    spans: list[tuple[int, int]] = []
    skeleton = _skeleton(line, spans)
    if skeleton is None:
        return None
    if skeleton is False:
        return command
    late: list[int] = []
    arrays = _array_spans(line, skeleton) if "=(" in skeleton and ("$(" in line or "`" in line) else []
    if _refused(skeleton, line) or (spans or arrays) and _refused_inside(line, skeleton, spans + arrays, 1, late):
        return None
    if "|" in skeleton and _ends_word(skeleton) and _LAST_STAGE_END.search(skeleton):
        for found in _LAST_STAGE_END.finditer(skeleton):
            if not _alone_in_stage(skeleton, found.end()):
                late.append(_pipeline_start(_masked(skeleton), found.start()))  # `pytest | exit`: zsh exits without waiting
                break  # the first one ends the line
    if broken:  # an arithmetic expansion that fails ends the line, as in `x=$((1/0)); pytest`
        merged: list[list[int]] = []
        for start, end in sorted(spans):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        for at, quoted in zip(broken, _quoted_at(line, broken)):
            k = bisect.bisect_right(merged, [at, len(line) + 1]) - 1
            if not quoted and not (k >= 0 and at < merged[k][1]) and not _alone_in_stage(skeleton, at):
                late.append(at)
                break
    if "!" in skeleton and "&&" in skeleton and (negated := _NEGATED_DEFINITION.search(skeleton)) and "&&" in skeleton[negated.end():]:
        late.append(negated.start())  # `! f() { :; } && pytest`: the definition exits 0, and the shells read its negation differently
    if "${" in line and _BRACE_IN_PARAMETER.search(_call_text(line)):
        return None  # `echo ${x:-{a}; pytest`: zsh counts the inner `{` and refuses the line, bash ends the parameter at the first `}`
    for found in (_EVAL_SUBSCRIPT.search(skeleton) if "eval" in skeleton else None,
                  _BAD_DECLARED.search(line) if "export" in line or "declare" in line or "typeset" in line else None):
        if found and not _alone_in_stage(skeleton, found.start()):
            late.append(found.start())  # zsh stops at `eval a[1]=1 true` (a pattern that matches nothing) and at `export 'a b'`
    if late:  # zsh stops at the pipeline whose backticks it can't parse, and bash runs nothing after it we can read
        cut = max((found.end() for found in re.finditer(r"&&|\|\||;|(?<![<>|&])&(?![&>])", skeleton[:min(late)])), default=0)
        command = line = line[:cut] + " " * (len(line) - cut)
        skeleton = skeleton[:cut] + " " * (len(skeleton) - cut)
        spans = [span for span in spans if span[1] <= cut]
    chain = "&&" in skeleton or "||" in skeleton
    constant = chain and (_settles(skeleton) or skeleton != line and _settles(line))
    subs = [(start, end, line[start:end]) for start, end in (*spans, *arrays)] if chain else []
    inner = spans and ("&&" in line or "||" in line) and _settles(line) and _inner_skips(line, spans, 1)
    if spans and "|" in line and _ends_word(line) and _LAST_STAGE_END.search(line):
        inner = [*(inner or []), *_exits_stage(line, spans, 1)]
    groups = [span for span in (*spans, *arrays) if line[span[0] - 2:span[0]] != "=("]  # the subshells the line holds
    ends = (_SHELL_ENDERS.search(skeleton)  # what may end a shell
            and any(mark in skeleton for mark in ("|", "&", "()"))  # where a subshell may hold it
            or "()" in skeleton or "function" in skeleton)  # or a function's body
    held = not ends and bool(groups) and ("()" in line or "function" in line)  # a function defined in a subshell
    held_wraps = _group_wraps(line, groups, 1) if groups and ("|" in line or "&" in line) and _SHELL_ENDERS.search(line) else []
    if not constant and not ends and not inner and not held and not held_wraps:
        return command
    masked = _masked(skeleton)
    out = list(command)
    skipped = _skipped(masked, subs, line) if constant else []
    if skipped:
        blanked = list(masked)
        for start, end in skipped:
            out[start:end] = blanked[start:end] = ":" + " " * (end - start - 1)
        masked = "".join(blanked)
    for start, end in inner or []:
        out[start:end] = ":" + " " * (end - start - 1)
    wrap, idle, cuts, alone, split = (_subshells(masked, "".join(out), groups) or ([], [], [], [], False)) if ends else ([], [], [], [], False)
    if groups and ("()" in line or "function" in line):
        for found in _group_functions(line, groups, 1):
            if found[0] == 3:
                split = True
            else:
                (idle, cuts, alone)[found[0]].append(found[1:])
    if split:
        return None  # a call that runs a body in one shell only: a definition in a last stage
    for start, end in cuts:  # what follows a function's `return` never runs
        out[start:end] = ":" + " " * max(0, end - start - 2) + ";" if end - start > 1 else ":"
    reach, blanked = -1, []
    for start, end in sorted(idle):  # a body inside another is blanked with it
        if end > reach:
            out[start:end] = ":" + " " * (end - start - 1)
            reach = end
            blanked.append((start, end))
    for start, end in (*wrap, *held_wraps):
        out[start], out[end - 1] = " ( " + out[start], out[end - 1] + " )"  # spaced, so `$(` plus `(` is no `$((`
    for start, end in alone:  # a body only a lone subshell call runs ends that subshell with its `exit`, not the shell
        k = bisect.bisect_right(blanked, (start, len(out))) - 1
        if k < 0 or blanked[k][1] <= start:
            out[start], out[end - 1] = "(" + out[start], out[end - 1] + ")"
    return "".join(out)


def _group_functions(line: str, groups: list[tuple[int, int]], depth: int) -> list[tuple]:
    """For the functions defined inside the groups and substitutions of the line, which are no function of the shell
    outside: `(0, span)` for each body no call in its group reaches, `(1, span)` for a cut, `(2, span)` for a body only a
    lone call in a subshell reaches, down to `_NESTING` groups deep, with each span placed on the whole line."""
    found: list[tuple] = []
    for start, end in groups:
        inner = line[start:end]
        if "()" not in inner and "function" not in inner:
            continue
        nested: list[tuple[int, int]] = []
        skeleton = _skeleton(inner, nested)
        if not skeleton or _refused(skeleton, inner):
            continue
        masked = _masked(skeleton)
        nested = [span for span in nested if inner[span[0] - 2:span[0]] != "=("]
        if read := _subshells(masked, inner, nested):
            found += [(kind, start + a, start + b) for kind, spans in enumerate((read[1], read[2], read[3])) for a, b in spans]
            if read[4]:
                found.append((3, start, end))
        if nested and depth < _NESTING:
            found += [(kind, start + a, start + b) for kind, a, b in _group_functions(inner, nested, depth + 1)]
    return found


# Constructs the reader does not model: a command that uses one reads as no check, the answer that costs one ask.
_NO_QUOTES = str.maketrans("", "", "'\"\\")
_RARE_WORDS = _Lazy(
    r"(?<![\w$./-])(?:trap|readonly|local|coproc|setopt|unsetopt|emulate|zmodload|autoload|errexit)(?![\w./-])"
    r"|(?<![\w$-])options(?:\[|\+?=)|(?<![\w${])(?:UID|EUID|PPID|BASHOPTS|SHELLOPTS)(?!\w)|(?<![\w$./-])TRAP[A-Z]+(?![\w.-])"
    r"|(?<![\w$.{-])(?:status|ARGC|HISTCMD|ZSH_SUBSHELL|BASH_VERSINFO)\+?=|(?<![\w$./-])(?:integer|float)\s+-[A-Za-z]*r"
    r"|(?<![\w$./-])ulimit\s+(?:-\S+\s+)*-[A-Za-z]*[up]"  # a limit on processes
    r"|(?<![\w$.-])shopt\s+(?:-[A-Za-z]+\s+)*-[A-Za-z]*o")
# A shell started with `-e` or `pipefail`, on a line with a literal failure that either one turns into a stop.
_SHELL_OPTION = r"(?:--(?:rcfile|init-file)[ \t]+[^\s-]\S*|--[\w-]*|[-+][A-Za-z]*o\s+\w+|[-+][A-Za-z]+)\s+"
_STOPPING_SHELL = _Lazy(r"(?<![\w$.-])(?:ba|z|da|k)?sh\s+(?:" + _SHELL_OPTION + r"){0,16}(?:-[A-Za-z]*e|-o\s+pipefail)")
# An option word past the 17 that `_STOPPING_SHELL` reads, so whether the shell stops on an error is unknown.
_MANY_OPTIONS = _Lazy(r"(?<![\w$.-])(?:ba|z|da|k)?sh\s+(?:" + _SHELL_OPTION + r"){17}(?=[-+])")
_LITERAL_FAILURE = _Lazy(r"(?<![\w$.-])(?:false|exit|return)(?![\w.-])|!\s")
_WORD_HINTS = ("trap", "readonly", "local", "coproc", "setopt", "unsetopt", "emulate", "zmodload", "autoload", "errexit", "options",
               "UID", "PPID", "SHELLOPTS", "BASHOPTS", "kill", "shopt", "TRAP", "status", "ARGC", "HISTCMD", "ZSH_SUBSHELL", "BASH_VERSINFO", "integer",
               "float", "ulimit")
_RARE_FDS = _Lazy(r"(?<![\w$.-])(?:[3-9]|[1-9]\d+)[<>]|\{[A-Za-z_]\w*\}\s*[<>]")  # a descriptor above 2, named or numbered
_RARE_DUPS = _Lazy(r"[<>]\s*&(?!(?:[0-2]|-)(?![^\s;&|()<>`]))|[<>]\s+&")  # a dup or move to anything but 0, 1, 2 or a close
# A substitution with an `exit`, a `return` or a `!` in it, one level of parentheses deep, and `! !`.
_RARE_SUBSTITUTIONS = _Lazy(r"\$\((?:[^()`]|\([^()`]*\))*?(?<=[(;&|{\n])\s*\(?\s*(?:(?:builtin|eval|command)\s+)?(?:(?:exit|return)(?![\w-])|!\s)"
                                 r"|`(?:[^`]*?[;&|{(\n])?\s*(?:(?:builtin|eval|command)\s+)?(?:(?:exit|return)(?![\w-])|!\s)|!\s+!")
_KILL = _Lazy(r"(?<![\w$.-])kill(?![\w.-])")
_OWN_PID = _Lazy(r"\$(?:\$|\{\$\}|\{?BASHPID)")
_COMMAND_ENDS = _Lazy(r"[;&|\n]")
_DEFAULT_WORD = _Lazy(r"\$\{#?\w*:?[-=+?]([^{}$\s]*)\}")  # the word in `${x:-word}` can be a command
_LEAD_HINTS = ("declare", "typeset", "export", "exec", "eval", "time", "nice", "command", "env")
# Wrappers that are programs, or that a shell runs as one, so an `exec` or `eval` after them is a program that is not there.
_PROGRAM_WRAPPERS = frozenset(("nice", "nohup", "env", "timeout", "gtimeout", "sudo", "doas", "stdbuf", "caffeinate", "unbuffer",
                               "chronic", "ionice", "xvfb-run", "command", "time", "arch"))
_BACKGROUND_HINTS = ("exit", "exec", "return", "logout")
_RAW_RARE = _Lazy(r"""\$'[^']*\\|[<>]\s*&\s*["'\\]""")  # `$'\x74rap'`, and a dup to a quoted word
_REMOVERS = _Lazy(r"(?<![\w$.-])unset(?![\w.-])")
_DOLLAR_QUOTE = _Lazy(r"(?<!\$)\$(?=['\"])")  # `$'set'` and `$"set"` are the word `set`, and `$$'x'` keeps its `$$`
_FUNCTION_WORD = _Lazy(r"(?<![^\s;&|(){}!])function[ \t]+[^\s;&|()<>]")  # `then function f`, `! function f`, a new line
_EVAL_RUNNERS = frozenset(("exec", "run", "npx", "pnpx", "bunx", "uvx", "x", "flock", "watch", "script"))
_REDIRECT_LEAD = _Lazy(r"\d*[<>]|&>")  # a redirect before the command word, as in `2>/dev/null declare -r x`
_FLAGGED_REMOVERS = _Lazy(r"(?<![\w$.-])(?:unset[ \t]+-|(?:unfunction|unhash|disable)(?![\w.-]))")
_SET_FLAGS = _Lazy(r"(?<![\w$.-])set\s+(?:[-+]\w*\s+)*[-+][A-Za-z]*[enoturbcijmqzZ]")
_SEGMENTS = _Lazy(r"[;|\n(){}`]|&&|(?<![<>])&(?!>)")
_ENV_ASSIGN = _Lazy(r"\w+=.*")
_PREFIXES = frozenset(("sudo", "nohup", "command", "builtin", "env", "time", "nice", "xargs", "eval", "!", "then", "do", "else", "if",
                       "while", "until", "sh", "bash", "zsh", "dash", "ksh", "elif", "noglob", "nocorrect", "repeat"))


_BRACES = _Lazy(r"[{}]|(?<![^\s;&|(])(?:function[ \t]+[^\s;&|(){}]+|[^\s;&|(){}=$`]+[ \t]*\(\))(?:\s*(\{))?")


def _nested_definition(text: str) -> bool:
    """Is a function defined inside the braces of another's body?"""
    stack: list[bool] = []  # each open brace: whether it opens a function's body
    bodies = 0  # the open braces that open a body
    for found in _BRACES.finditer(text):
        word = found[0]
        if word == "}":
            if stack:
                bodies -= stack.pop()
        elif word == "{":
            stack.append(False)
        else:
            if bodies:
                return True
            if found[1]:
                stack.append(True)
                bodies += 1
    return False


_BACKGROUND_TOKEN = _Lazy(r"\b(?:exit|exec|return|logout)\b|&&|\|\||(?<![&>|<])&(?![&>])|\n")


def _background_end(text: str) -> bool:
    """Whether an `exit`, `exec`, `return` or `logout` comes before an `&&` or `||` in a list that ends in a lone `&`:
    zsh ends its own shell there where bash ends only a subshell."""
    state = 0
    for token in _BACKGROUND_TOKEN.finditer(text):
        word = token[0]
        if word == "\n":
            state = 0
        elif word == "&":
            if state == 2:
                return True
        elif word in ("&&", "||"):
            state = 2 if state else 0
        else:
            state = state or 1
    return False
_BRACE_IN_SUBSTITUTION = _Lazy(r"\$\{[^}$()\s]{0,40}\$\([^()}]{0,80}\{")


def _rare(command: str, posix: bool = True) -> bool:
    """Whether the command uses a construct the reader does not model, with its quotes and backslashes taken out:
    the shells differ on these, or fail on them in ways that depend on state the reader does not follow."""
    if "\\\n" in command:
        command = command.replace("\\\n", "")  # a line continuation joins the words it splits
    text = (_DOLLAR_QUOTE.sub("", command) if "$'" in command or '$"' in command else command).translate(_NO_QUOTES)
    if not posix and "`" in text:
        text = text.replace("`", "")  # PowerShell's escape
    braced = text
    if "${" in text:
        text = _DEFAULT_WORD.sub(r"\1", text)
    if "kill" in text and _KILL.search(text) and "$" in text and any(
            _KILL.search(part) and _OWN_PID.search(part) for part in _COMMAND_ENDS.split(text) if "kill" in part):
        return True
    if ("$'" in command or "&" in command) and _RAW_RARE.search(command) or any(word in text for word in _WORD_HINTS) and _RARE_WORDS.search(text):
        return True
    if "<" in text or ">" in text:
        if _RARE_FDS.search(text) or "&" in text and _RARE_DUPS.search(text):
            return True
    if "sh" in text and (_STOPPING_SHELL.search(text) and _LITERAL_FAILURE.search(text) or _MANY_OPTIONS.search(text)):
        return True
    if ("$(" in text or "`" in text or "!" in text) and _RARE_SUBSTITUTIONS.search(text):
        return True
    if "set" in text and _SET_FLAGS.search(text) or "unset" in text and (
            _FLAGGED_REMOVERS.search(text) or _REMOVERS.search(text) and (_DEFINES.search(text) or _FUNCTION_WORD.search(text))) or (
            "unfunction" in text or "unhash" in text or "disable" in text) and _FLAGGED_REMOVERS.search(text):
        return True
    if "${" in braced and (braced.count("${") > braced.count("}") or _BRACE_IN_SUBSTITUTION.search(braced)):
        return True
    if "&" in text and any(word in text for word in _BACKGROUND_HINTS) and _background_end(text):
        return True
    if ("()" in text or "function" in text) and _nested_definition(text):
        return True
    if not any(word in text for word in _LEAD_HINTS):
        return False
    for segment in _SEGMENTS.split(text):
        lead = True  # only prefixes of a command come before the word
        wrapped = False  # past a program wrapper, its flags, their values, numbers and assignments
        words = segment.split()
        for k, word in enumerate(words):
            name = word.rsplit("/", 1)[-1]
            after = words[k + 1] if k + 1 < len(words) else ""
            if lead and name in ("declare", "typeset", "export"):
                if any(item[:1] in "-+" and item[1:2].isalpha() for item in words[k + 1:]):
                    return True
            elif lead and name == "exec" and ("<" in segment or ">" in segment):
                return True
            elif name == "nice" and after == "-n" and k + 2 < len(words) and words[k + 2].isascii() and words[k + 2].isdecimal() \
                    and len(words[k + 2]) < 3:
                pass  # `nice -n 19` takes a plain increment the way every shell runs it
            elif name in ("time", "nice") and after[:1] == "-" or name == "command" and after[:1] == "-" and after not in ("-v", "-V"):
                return True
            elif name in ("timeout", "gtimeout") and after and not (after.isascii() and after.isdecimal() and len(after) < 9):
                return True
            elif name in ("exec", "eval") and wrapped or name == "eval" and k and words[k - 1].rsplit("/", 1)[-1] in _EVAL_RUNNERS:
                return True  # a program that runs `eval` finds no such program
            elif name == "env":
                j, assigned = k + 1, False
                while j < len(words):
                    if words[j] == "-i" and not assigned:
                        j += 1
                    elif words[j] == "-u" and not assigned and j + 1 < len(words):
                        j += 2
                    elif _ENV_ASSIGN.fullmatch(words[j]):
                        assigned, j = True, j + 1
                    else:
                        break
                if j < len(words) and words[j][:1] == "-":
                    return True
            lead = lead and (word[:1] == "-" or name in _PREFIXES or bool(_ENV_ASSIGN.fullmatch(word)) or bool(_REDIRECT_LEAD.match(word))
                             or k > 0 and (words[k - 1] == "repeat" or words[k - 1][-1] in "<>"))
            wrapped = name in _PROGRAM_WRAPPERS or wrapped and (
                word[:1] == "-" or word.isdecimal() or bool(_ENV_ASSIGN.fullmatch(word)) or k > 0 and words[k - 1][:1] == "-")
    return False


@_or_else(False)
def is_check(command: str, rewrite=None, depth: int = 0, posix: bool = True) -> bool:
    """Whether a part of this shell command runs a check tool past any wrappers (`sudo`, `npx`, `uv run`, `docker exec`);
    a tool named elsewhere (`pip install pytest`, a quoted message, a heredoc line) is only a mention unless it
    follows `--`, and `rewrite` changes the split words first, down to `_NESTING` shells deep."""
    global _code_left
    if not depth:
        _code_left = _CODE_LIMIT
        command = command.replace("\0", "\0\0")  # so no code in it is a lone `_CHECKED`
    if depth > _NESTING:
        return False
    kept = _without_heredocs(command, True)
    if "builtin" in kept and "eval" in kept:
        kept = _BUILTIN_EVAL.sub(lambda found: " " * len(found[1]), kept)  # `builtin eval` is `eval`
    if "eval" in kept and "--" in kept:
        kept = _EVAL_DASHES.sub(lambda found: found[1] + "eval   ", kept)  # `eval -- x` is `eval x`, whatever reads `eval` next
    if not depth and _rare(kept, posix):
        return False
    if posix and (kept := _unrefused(kept)) is None:
        return False
    # The pipe that ends a heredoc's line takes the command after the heredoc, not the code the heredoc stands for.
    if "|" in kept and _EMPTY_PIPE.search(_bare(kept.replace(f"python -c '{_CHECKED}'", ""))):
        return False
    tags, closes = ([], {}) if posix else (None, None)  # a rewrite keeps one list of words per simple command
    parts = _parts(kept, True, tags=tags, closes=closes)
    if "esac" in kept or re.search(r"[)`]/", kept):  # a pattern of a `case`, or the rest of a path such as `$(pwd)/src/test`, stands where a command does
        parts = [["true" if _BARE_SCRIPT.fullmatch(word) else word for word in words] for words in parts]
    skip_to, later = 0, []  # read nothing before `skip_to`, and from each `later` start on, nothing before its end
    for n, words in enumerate(rewrite(parts) if rewrite else parts):
        if n % 1024 == 1023 and not _charge(0):  # a long command read past the hook run's budget: the rest is no check
            return False
        while later and later[0][0] <= n:
            skip_to = max(skip_to, heapq.heappop(later)[1])
        if n < skip_to:
            continue  # a `set -n` or an `exec` before it ended the subshell it is in
        shell, opened = tags[n] if tags else (0, 0)
        start = words[0] == "}" and words[1:2] in _AFTER_GROUP
        if _runs_check(words, _find(words, start, 0, _known), rewrite, depth):
            return True
        if posix and _replaces_shell(words):  # `exec` with a command ends its shell, whether that command runs or not
            if not shell and not opened:
                return False
            end = closes.get(shell, len(parts)) if shell else len(parts)
            if opened:  # `exec true $(pytest)` runs pytest first
                heapq.heappush(later, (closes.get(opened, len(parts)), end))
            else:
                skip_to = end
    return False


def _replaces_shell(words: list[str], depth: int = 0) -> bool:
    """Is this `exec` with a command, `exit`, `logout` or `return`, past the words that leave it the shell's own and inside
    `eval`, which end the shell, or replace it when the command can't run? An `exec` with only redirects, as in
    `exec 3>f`, keeps the shell. zsh ends on `logout` and a `return` outside a function and bash goes on, so both are read as ending."""
    k = _command_at(words)
    if k < len(words) and words[k] == "eval":
        if depth >= _NESTING:
            return False
        text = " ".join(words[k + 1:])
        tags: list = []  # what the string's own skips and subshells leave of it
        parts = _parts(_unrefused(text) or text, True, tags=tags, closes={})
        return any(not tag[0] and _replaces_shell(part, depth + 1) for part, tag in zip(parts, tags))
    return k < len(words) and (words[k] in ("exit", "logout", "return") or words[k] == "exec"
                               and any(not re.fullmatch(r"\d+|\{\w+\}", word) for word in words[k + 1:]))


_WORD_RUN = _Lazy(r"[^\\'\" \t\r<>;&|()`\n]+")
_QUOTED_RUN = _Lazy(r'[^"\\]*')


_QUOTED_SUBSTITUTION = _Lazy(r"\$\((?!\()|`")
_BACKTICK_END = _Lazy(r"(?:[^\\`]|\\.)*`?", re.S)


_SHELL_IDS = itertools.count(1)


_FD_NUMBER = _Lazy(r"[0-9]+")


def _quoted_word(word: str, escaped: int | None, leading: bool) -> str:
    """A word as the shell reads it once quoted, in command position: `'time'` is the program, as `\\time` is, and a word with
    a quote or a backslash before its `=` names a command, as in `\\time=1`, and is no assignment. `leading` is whether
    every word before it is a keyword or an assignment."""
    if escaped is None or not leading:
        return word
    if word == "time":
        return "/usr/bin/time"
    return "./" + word if 0 <= escaped <= word.find("=") and _ASSIGN.match(word) else word


# A substitution glued into an argument, as in `make -j$(nproc) test`. One with quotes or another inside splits the command.
_SHORT_SUBSTITUTION = _Lazy(r"\$\([^()`'\"\\#\n]{0,200}\)|`[^`'\"\\#\n]{0,200}`")
_WORD_ENDS = frozenset(("", *" \t\r\n;&|()<>"))


def _parts(command: str, subs: bool = False, nest: int = 0, tags: list | None = None, closes: dict | None = None,
           shell: int = 0) -> list[list[str]]:
    """The command's simple commands as words, split at separators outside quotes, with quotes, comments and
    redirection targets removed. With `subs`, a `$(...)` or backticks in double quotes or in an array adds the simple
    commands inside it, ahead of the one it is in, down to 4 deep. `tags` gets, for each simple command, the subshell
    it is in (0 for none, else `shell` or one opened here) and the one a substitution right after it opens, as in
    `exec true $(pytest)`; `closes` gets, for each subshell, how many simple commands came before it closed."""
    parts: list[list[str]] = []
    inside: list[int] = []  # the subshells open here: an id each, negative for backticks
    words: list[str] = []
    word: str | None = None
    quote, i, target = None, 0, False
    leading = True  # whether every word so far in `words` is a keyword or an assignment
    escaped: int | None = None  # where the first quote or backslash of this word stands in it
    has_brace = "${" in command
    brace = 0  # the `${` this word holds that no `}` closes: its spaces and `#` are no break and no comment
    steps = 0
    while i < len(command):
        steps += 1
        if not steps & 1023 and not _charge(0):
            raise _TimeUp
        c = command[i]
        if quote and c != quote and c != "\\":
            end = command.find(quote, i) if quote == "'" else _QUOTED_RUN.match(command, i).end()
            end = len(command) if end < 0 else end
            found = subs and quote == '"' and _QUOTED_SUBSTITUTION.search(command, i, end)
            if found:  # the substitution may hold quotes of its own, so it is read whole
                end = _substitution_end(command, found.start())
                if nest < 4:
                    parts += _substitution_parts(command, found.start(), end, nest, tags, closes)
            word += command[i:end]
            i = end
            continue
        if quote:
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"' and i + 1 < len(command):
                i += 1
                word += command[i]
            else:
                word += c
        elif c == "\\":
            i += 1
            escaped = len(word or "") if escaped is None else escaped
            if word is None and command.startswith("time", i) and command[i + 4:i + 5] in ("", " ", "\t"):
                word, i = "/usr/bin/time", i + 3  # `\time` is the program, which takes no `x=1` before its command
            elif i < len(command) and command[i] != "\n":
                word = (word or "") + command[i]
        elif c in "'\"":
            quote, word = c, word or ""
            escaped = len(word) if escaped is None else escaped
        elif c == "#" and word is None:
            end = command.find("\n", i)
            i = len(command) if end < 0 else end
            continue
        elif c == "(" and word and _ARRAY_NAME.fullmatch(word):  # `x=(a b)` is one word, and only a substitution in it runs
            end = _array_end(command, i)
            if subs and nest < 4 and ("$(" in command[i:end] or "`" in command[i:end]):
                n = i + 1
                while found := _ARRAY_SUBSTITUTION.search(command, n, end):
                    n = _substitution_end(command, found.start("at")) if found["at"] else found.end()
                    if found["at"]:
                        parts += _substitution_parts(command, found.start("at"), n, nest, tags, closes)
            word += command[i:end]
            i = end
            continue
        elif (c in "(`" and tags is not None and words and not leading and not target and not brace and nest < 4
              and not (c == "`" and inside and inside[-1] < 0) and (found := _SHORT_SUBSTITUTION.match(command, i - (c == "(")))
              and ((word or "") != "$"[c == "`":] or command[found.end():found.end() + 1] not in _WORD_ENDS)):
            parts += _substitution_parts(command, found.start(), found.end(), nest, tags, closes)
            word = (word or "") + command[i:found.end()]
            i = found.end()
            continue
        elif brace and c in ";&|<>":
            word += c  # `${x:-a;pytest }` is one word
            i += 1
            continue
        elif c in " \t\r<>" or c in _SEPARATORS:
            if word is not None:
                if brace and c in " \t":
                    word += c
                    i += 1
                    continue
                if not target and not (c in "<>" and _FD_NUMBER.fullmatch(word) and command[i - len(word):i] == word):
                    words.append(word if escaped is None else _quoted_word(word, escaped, leading))
                    leading = leading and (words[-1] in _KEYWORD_WORDS or bool(_ASSIGN.match(words[-1])))
                word, target, escaped = None, False, None
                if brace:
                    brace = 0
            if c in "<>" or c == "&" and command.startswith("&>", i):
                target = True
                i += command.startswith((">&", "<&", "&>"), i)  # `2>&1` and `&>f` are one redirect, no separator
            elif c in _SEPARATORS:
                target = False
                opened = 0
                if tags is not None and (c == "(" or c == "`" and not (inside and inside[-1] < 0)):
                    opened = next(_SHELL_IDS) * (-1 if c == "`" else 1)
                if words:
                    parts.append(words)
                    words, leading = [], True
                    if tags is not None:
                        tags.append((abs(inside[-1]) if inside else shell,
                                     abs(opened) if c == "`" or i and command[i - 1] in "$<>" else 0))
                if opened:
                    inside.append(opened)
                elif tags is not None and c in ")`" and inside:
                    closes[abs(inside.pop())] = len(tags)
        else:
            end = _WORD_RUN.match(command, i).end()
            word = (word or "") + command[i:end]
            if has_brace and (brace or command.find("${", i, end) >= 0):
                brace = max(0, brace + command.count("${", i, end) - command.count("}", i, end))
            i = end
            continue
        i += 1
    if word is not None and not target:
        words.append(word if escaped is None else _quoted_word(word, escaped, leading))
    if words:
        parts.append(words)
        if tags is not None:
            tags.append((abs(inside[-1]) if inside else shell, 0))
    return parts


def _heredoc_fd(line: str, at: int) -> int:
    """The descriptor the heredoc whose `<<` starts at `at` feeds: 0 unless a number stands alone right before it."""
    digits = re.search(r"\d{1,9}$", line[max(0, at - 9):at])
    start = at - len(digits[0]) if digits else at
    return int(digits[0]) if digits and (start == 0 or line[start - 1] in " \t;&|(") else 0


# In an array: single-quoted text, which nothing runs in, or a substitution, unquoted or in double quotes.
_ARRAY_SUBSTITUTION = _Lazy(r"'[^']*'?|\\.|(?<![^\s(])#[^\n]*|(?P<at>\$\((?!\()|`)", re.S)


def _substitution_end(command: str, at: int) -> int:
    """Where the `$(...)` or backtick substitution that starts at `at` ends."""
    return _array_end(command, at + 1) if command[at] == "$" else _BACKTICK_END.match(command, at + 1).end()


def _substitution_parts(command: str, at: int, end: int, nest: int, tags: list | None, closes: dict | None) -> list[list[str]]:
    """The simple commands inside the substitution at `command[at:end]`, tagged in `tags` as in a subshell of its own."""
    if not _charge(0):
        raise _TimeUp
    inner = command[at + 2 if command[at] == "$" else at + 1:end]
    inner = inner[:-1] if inner.endswith(")" if command[at] == "$" else "`") else inner
    shell = next(_SHELL_IDS)
    parts = _parts(inner, True, nest + 1, tags, closes, shell)
    if closes is not None:
        closes[shell] = len(tags)
    return parts


def _array_end(command: str, i: int) -> int:
    """Where the array that opens with the `(` at `i` ends, past its quotes, comments and any parentheses inside it."""
    depth, quote = 0, None
    while i < len(command):
        c = command[i]
        if quote:
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"':
                i += 1
        elif c == "\\":
            i += 1
        elif c == "#" and command[i - 1] in " \t\n(":
            i = command.find("\n", i)
            if i < 0:
                return len(command)
        elif c in "'\"":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth:
                return i + 1
        i += 1
    return len(command)


def _without_heredocs(command: str, runs: bool = False) -> str:
    """The command without the lines a heredoc feeds to a program, unless that program is a shell; with `runs`, a shell
    that runs them, and a heredoc a Python runs as code becomes `python -c` with `_CHECKED` when that code is a check."""
    if "<<" not in command:
        return command
    kept: list[str] = []
    waiting: list[tuple[str, str]] = []
    open_: list[str] = []
    code: list[str] | None = None
    defined, read = False, 0  # whether a function definition stands before, in the kept lines read up to `read`
    joined = False  # whether the line before ended in an unquoted heredoc's backslash, which joins this one to it
    for line in command.split("\n"):
        if waiting:
            dash, delimiter, quoted, _ = waiting[0]
            line = line.lstrip("\t") if dash and not joined else line
            if line == "\\" and not quoted and not joined:  # bash drops it and reads the next line as a new one
                continue
            raw, line = line, line.rstrip("\r")
            # Inside `$(...)` the closing parenthesis can follow the delimiter, and the command goes on after it.
            if joined or (raw != delimiter and not ("(" in open_ and raw.startswith(delimiter + ")"))):
                joined = not quoted and (len(raw) - len(raw.rstrip("\\"))) % 2 == 1
                if code is not None:
                    code.append(line)
                continue
            waiting.pop(0)
            if code is not None:
                body = "\n".join(code) if quoted else _unquoted(code)
                kept.append(f"python -c '{_CHECKED}'" if body and _code_tests(body) else "")  # so the code is read once
                code = None
            line = raw[len(delimiter):]
            if waiting or not line:
                continue
        kept.append(line)
        opened = _heredocs(line, open_)
        if not runs and any(tag == "\n" for _, tag, _, _ in opened):  # an unreadable tag hides no line from a write or a job
            opened = []
        parts = _parts(line) if opened else []
        stdin = any(_heredoc_fd(line, span[0]) == 0 for _, _, _, span in opened)
        if opened and not stdin or opened and not any(_base(words[j]) in _SHELLS
                              and not (runs and (_noexec(words, j) or _unsure_options(words, j) or _takes_c(words, j)
                                                  or _given_script(words, j)))
                              for words in parts
                              for j in [_unwrap(words, _find(words, 0, 0, _known))] if j < len(words)):
            waiting = opened
            if runs and len(opened) == 1 and not defined:  # a heredoc after a definition counts as never run
                defined = any(_DEFINES.search(_bare(seen)) for seen in [*kept[read:-1], line[:opened[0][3][0]]])
                read = len(kept) - 1
            code = [] if runs and len(opened) == 1 and not defined and _feeds_python(line, *opened[0][3]) else None
    return "\n".join(kept)


def _heredocs(line: str, open_: list[str]) -> list[tuple[str, str, bool, tuple[int, int]]]:
    """The heredocs a line opens as (dash, delimiter, whether the tag is quoted, span): a `<<` outside quotes, comments
    and arithmetic. `open_` holds the quotes and parentheses still open, carried from line to line."""
    found: list[tuple[str, str, bool, tuple[int, int]]] = []
    j = 0
    while j < len(line):
        c, top = line[j], open_[-1] if open_ else ""
        if top == "'":
            if c == "'":
                open_.pop()
        elif c == "\\":
            j += 1
        elif top == '"' and c == '"':
            open_.pop()
        elif line.startswith("$((", j) or (top != '"' and line.startswith("((", j)):
            open_.append("((")
            j += 2 if c == "$" else 1
        elif line.startswith("$(", j):
            open_.append("(")
            j += 1
        elif top == "((":
            if line.startswith("))", j):
                open_.pop()
                j += 1
        elif top == '"':
            pass
        elif c in "'\"(":
            open_.append(c)
        elif c == ")" and top == "(":
            open_.pop()
        elif c == "#" and (j == 0 or line[j - 1] in " \t;&|()"):
            break
        elif m := _HEREDOC.match(line, j):
            quoted = bool(re.search(r"['\"\\]", m[2])) or line[m.end():m.end() + 1] in ("'", '"', "\\")  # or a quote left open
            tag = _TAG_QUOTE.sub(lambda q: q[1] if q[1] is not None else q[3] if q[3] is not None
                                 else re.sub(r'\\([\\"$`])', r"\1", q[2]), m[2])
            # A `$` before a quote: bash drops it, zsh keeps it before `"`, so no line is read as its end.
            if re.search(r"\$['\"]", _TAG_QUOTE.sub(lambda q: q[0][0], m[2]) + line[m.end():m.end() + 1]):
                tag = "\n"
            if tag != "\n" and line.startswith("\r", m.end()):  # the shell's tag word keeps a carriage return after it
                tag += "\r"
            found.append((m[1], tag, quoted, m.span()))
            j = m.end()
            continue
        j += 1
    return found


def _base(word: str) -> str:
    name = word.rsplit("/", 1)[-1]
    return name[:-4] if name.lower().endswith((".exe", ".cmd", ".bat")) else name


def _named(word: str) -> bool:
    """A check tool, a wrapper or an interpreter, by its name."""
    return _base(word) in _COMMANDS or bool(_PYTHON.fullmatch(_base(word)))


def _known(word: str) -> bool:
    """A word that names a command this module reads: a check tool, a wrapper, an interpreter or a check script."""
    return _named(word) or bool(_VARIABLE.fullmatch(word) or _SCRIPT.fullmatch(word))


def _find(words: list[str], i: int, positionals: int, wanted, values: set | None = None, assigns=_ASSIGN) -> int:
    """The index of the next command word from `i`, past assignments that match `assigns` when given, `positionals`
    other words and flags with the value each takes: the next word unless it is `wanted`, or, when `values` is given,
    only for a flag in it."""
    flags = True
    while i < len(words):
        word = words[i]
        if flags and word == "--":
            flags, i = False, i + 1
        elif flags and word.startswith(("-", "+")) and len(word) > 1:
            i += 1
            if "=" not in word and i < len(words) and (word in values if values is not None else (
                    not words[i].startswith(("-", "+")) and not wanted(words[i]))):
                i += 1
        elif assigns and assigns.match(word):
            i += 1
        elif positionals and not wanted(word):
            positionals, i = positionals - 1, i + 1
        else:
            return i
    return i


def _after_duration(words: list[str], i: int) -> int | None:
    """The index of the command a `timeout` at `words[i]` runs, past its duration; None when the word where the duration
    goes is no whole number of seconds, as in `timeout pytest`, which runs nothing."""
    given = words[i + 1].lstrip(" \t\n\v\f\r") if i + 1 < len(words) else ""  # both skip leading white space
    return i + 2 if given.isascii() and given.isdecimal() else None


def _command_words(words: list[str], i: int) -> list[int]:
    """Where the command word at `i` and the two after it stand, which can name a wrapper together, past a container tool's
    own flags."""
    spots, tool = [i], _base(words[i])
    while len(spots) < 3 and tool in _OWN_FLAGS:
        k, (values, switches) = spots[-1] + 1, _OWN_FLAGS[tool]
        while k < len(words) and words[k].startswith("-"):
            flag, given, _ = words[k].partition("=")
            if flag in values:
                k += 1 if given else 2
            elif flag in switches or not flag.startswith("--") and flag[:2] in values:  # `-fa.yml`
                k += 1
            else:
                break
        if k >= len(words):
            return spots
        spots.append(k)
        tool = f"{tool} {words[k]}"
    return spots + list(range(spots[-1] + 1, min(len(words), spots[-1] + 4 - len(spots))))


def _unwrap(words: list[str], i: int, crossed: list | None = None) -> int:
    """The index of the command that runs once the wrappers from `i` are past. Into `crossed` goes the name of each wrapper
    past, then False after a `timeout` that can't run its command, or None for one it can't tell."""
    crossed = [] if crossed is None else crossed
    shell = not (i and _ASSIGN.match(words[i - 1]))  # `time` is the shell's own only where a keyword can be, not after `x=1`
    assigned = False  # whether the wrapper before is `eval` with assignments, as in `eval x=1 time pytest`
    named = any(name not in _SHELL_ASSIGNS for name in crossed if name)  # whether a wrapper past is no shell assignment
    while i < len(words):
        spots = _command_words(words, i)
        named_by = [_base(words[i]), *(words[k] for k in spots[1:])]
        key = next((k for k in (" ".join(named_by[:n]) for n in (3, 2, 1)) if k in _WRAPPERS), None)
        if key is None:
            # `op run -- pytest`: a command this module doesn't know runs the one named after its `--`.
            try:
                k = len(words) if _known(words[i]) else words.index("--", i + 1)
            except ValueError:
                k = len(words)
            if k + 1 < len(words) and _named(words[k + 1]):
                crossed.append(None)
                i = k + 1
                continue
            return i
        if key == "!" and (not shell or named):
            crossed.append(None)
            return len(words)  # `!` is a command name after a wrapper or an assignment, which no shell finds
        if _WRAPPERS[key] is None or key == "time" and assigned and "/" not in words[i]:
            crossed.append(None)
            return len(words)  # zsh refuses `eval x=1 time pytest`
        if key == "xargs":
            crossed += [key, False]
            return len(words)  # macOS `xargs` runs nothing on empty input, and the reader can't see the input
        own = key in _SHELL_ASSIGNS and "/" not in words[i] and (shell or key != "time")
        assigns = (_EVAL_ASSIGN if key == "eval" else _ASSIGN) if own else _PLAIN_ASSIGN if key in _TAKE_ASSIGNS else None  # `env time FOO=1` runs `FOO=1`
        command = _find(words, spots[key.count(" ")] + 1, _WRAPPERS[key], _known, _VALUE_FLAGS.get(key), assigns)
        shell = own and not any(_ASSIGN.match(word) for word in words[i + 1:command])  # `eval x=1 time`
        assigned = key == "eval" and own and not shell
        if key == "env" and "-i" in words[i + 1:command] and not any(w.startswith("PATH=") for w in words[i + 1:command]) and (
                words[command:command + 1] not in (["true"], ["false"])):  # the system path has those two
            crossed += [key, None]
            return len(words)  # `env -i pytest`: with no path to look in, nothing runs
        if key in ("timeout", "gtimeout"):
            command = _after_duration(words, i)
            if command is None:
                crossed += [key, False]
                return len(words)  # `timeout pytest`, `timeout -k 5 pytest`: no duration it can read, so nothing runs
        if any(w in _LINE_FLAGS.get(key, ()) for w in words[i + 1:command]):
            return i
        crossed.append(key)
        named = named or key not in _SHELL_ASSIGNS
        i = command
    return i


def _runs_check(words: list[str], i: int, rewrite=None, depth: int = 0) -> bool:
    """Does the command at `words[i]` run a check?"""
    while (i := _unwrap(words, i, (crossed := []))) < len(words):
        runner = crossed[-1] if crossed and crossed[-1] in _TASK_RUNNERS else None
        if runner == "hatch run" and ":" in words[i]:  # `test:pytest` runs `pytest` in the environment `test`
            words = [*words[:i], words[i].rpartition(":")[2], *words[i + 1:]]
        word = words[i]
        if runner and (_TASK.fullmatch(word) or _SUITE.fullmatch(word)):
            return not _prints(words[i + 1:])
        name = _base(word)
        pair = " ".join([name, *words[i + 1:i + 2]])
        python = bool(_PYTHON.fullmatch(name) or _VARIABLE.fullmatch(word)) or pair == "coverage run"
        if name in _LINE_FLAGS:
            k = next((k for k in range(i + 1, len(words)) if words[k] in _LINE_FLAGS[name]), len(words))
            return k + 1 < len(words) and is_check(words[k + 1], rewrite, depth + 1)
        if name in _WINDOWS_SHELLS:
            k, script = ((1 + next((n for n in range(i + 1, len(words)) if words[n].lower() in ("/c", "/k", "/r")), len(words)), False)
                         if name == "cmd" else _powershell_line(words, i + 1))
            if script:
                return k < len(words) and _powershell_script_runs_check(words, k, rewrite)
            # The first word is the command, or a whole command line; a later word that holds a space or an `&` was quoted.
            return k < len(words) and is_check(" ".join([words[k], *map(shlex.quote, words[k + 1:])]), rewrite, depth + 1,
                                               posix=False)
        if name in _SHELLS:
            if _noexec(words, i) or _unsure_options(words, i):
                return False
            stdin = False  # with `-s` the shell reads its commands from stdin and a script word is only an argument
            for k in range(i + 1, len(words)):
                flag = words[k]
                if flag == "--":  # the word after it is the script, even one that starts with `-`
                    return k + 1 < len(words) and not stdin and _script_runs_check(words, k + 1)
                if flag.startswith("-") and not flag.startswith("--") and "c" in flag:
                    return k + 1 < len(words) and is_check(words[k + 1], rewrite, depth + 1)
                stdin = stdin or flag.startswith("-") and not flag.startswith("--") and "s" in flag
                if not flag.startswith(("-", "+")) and not re.fullmatch(r"[-+]\w*o", words[k - 1]):
                    return not stdin and _script_runs_check(words, k)
            return False
        if python or name in _INLINE:
            k = i + (2 if pair == "coverage run" else 1)
            if name == "node":
                words = [*words[:k], *(m[1] if (m := _MODULE_FILE.fullmatch(w)) and m[1] in _RUNNERS else w for w in words[k:])]
            letters, longs = _INLINE["python" if python else name]
            while k < len(words) and words[k].startswith("-") and len(words[k]) > 1:
                flag, k = words[k], k + 1
                # In `-Wc` the `c` is the value of `-W`.
                if flag in longs or (not flag.startswith("--") and flag[-1] in letters
                                     and not (python and re.search(r"[WXm]", flag[1:-1]))):
                    return python and flag[-1] == "c" and k < len(words) and _code_tests(words[k])
                if name == "node" and flag == "--test":
                    return not _prints(words[k:])
                if name == "node" and flag in ("-c", "--check") or name == "ruby" and re.fullmatch(r"-[wvdlpa]*c[wvdlpa]*", flag):
                    return False  # a syntax check, which runs none of the file
                if python and flag == "-m":
                    break
                if k < len(words) and not words[k].startswith("-") and not _known(words[k]):
                    k += 1
            if k >= len(words) or not _known(words[k]):
                return False
            i = k
            continue
        if name in _PACKAGE_MANAGERS:
            i = _package_task(words, i, name)
            if i is None or i >= len(words):
                return False
            if _TASK.fullmatch(words[i]) or _SUITE.fullmatch(words[i]) or words[i] == "t":
                return not _prints(words[i + 1:])
            continue
        rest = words[i + 1:]
        if _prints(rest) or _lists(words, i, name):
            return False
        if pair in _FORMATTERS or name in _FORMATTERS:
            return any(w in _FORMAT_CHECKS for w in rest)
        if name in _RUNNERS or name.lower() == "invoke-pester":
            return True
        if name in _SUBCOMMAND:
            k = _find(words, i + 1, 0, _known, _VALUE_FLAGS.get(name))
            return k < len(words) and words[k] in _SUBCOMMAND[name]
        if name == "composer":
            return _composer_runs_check(words, i)
        if name in _TASK_FIRST:
            k = _find(words, i + 1, 0, _TASK.fullmatch, _VALUE_FLAGS.get(name))
            return k < len(words) and bool(_TASK.fullmatch(words[k]) or name == "task" and _SUITE.fullmatch(words[k]))
        if name in _TASK_ANY:
            # make's dry run, question, touch and version modes, alone or in a cluster before a flag that takes a value
            if name.endswith("make") and any(re.match(r"-[^-CfIoOEWjlnqt]*[nqtv]", w) or w in ("--question", "--touch")
                                             for w in rest):
                return False
            values = _VALUE_FLAGS.get(name, ())
            if name == "nx":
                if any(w.startswith("--graph") for w in rest):  # it draws the tasks and runs none
                    return False
                rest = [t for n, w in enumerate(rest) for t in (
                    w.partition("=")[2].split(",") if w.partition("=")[0] in _NX_TARGETS else w.split(",") if n and rest[n - 1] in _NX_TARGETS else [w])]
            # `just deploy unit` gives the recipe `deploy` an argument; `make` takes any number of goals.
            suite = len(rest) if name.endswith("make") else 1 + _find(rest, 0, 0, _SUITE.fullmatch, values) if name == "just" else 0
            # A task may carry its project, as in `gradle :app:test` or `nx run web:lint`. Gradle's build task runs
            # its check task; any other bare build only compiles.
            return any(_TASK.fullmatch(w) or _TASK.fullmatch(task := w.rsplit(":", 1)[-1])
                       or name.startswith("gradle") and (task == "build" or _GRADLE_CHECK.fullmatch(task))
                       or name == "sbt" and _SBT_CHECK.fullmatch(w) or n < suite and _SUITE.fullmatch(w)
                       for n, w in enumerate(rest) if not (n and rest[n - 1] in values))
        return _script_runs_check(words, i)
    return False


_COMPOSER_OWN = {"validate", "check-platform-reqs"}  # composer's own commands, whose names hold a check word


def _composer_runs_check(words: list[str], i: int) -> bool:
    """`composer test`, `composer run-script lint`: a script named for a check; `composer validate` is composer's own."""
    k = _find(words, i + 1, 0, lambda word: False, _VALUE_FLAGS["composer"])
    run = k < len(words) and words[k] in ("run", "run-script")
    if run:
        k = _find(words, k + 1, 0, lambda word: False, _VALUE_FLAGS["composer"])
    return k < len(words) and bool(_TASK.fullmatch(words[k])) and (run or words[k] not in _COMPOSER_OWN)


def _script_runs_check(words: list[str], i: int) -> bool:
    """A script named for a check, or a shell script given a test file to run, as in `bash run.sh tests/test_a.py`."""
    script, args = words[i], words[i + 1:]
    # A test file may carry a test's line or id: spec/a_spec.rb:12, tests/test_a.py::test_b.
    named = _SCRIPT.fullmatch(script) or _BARE_SCRIPT.fullmatch(script) or (script.endswith(".sh") and any(
        _SCRIPT.fullmatch(re.split(r"[:\[]", w, maxsplit=1)[0]) for w in args))
    return bool(named) and not _prints(args)


def _powershell_script_runs_check(words: list[str], k: int, rewrite) -> bool:
    """Is the script `-File` names at `words[k]` a PowerShell script named for a check?"""
    script = words[k].replace("\\", "/")
    if rewrite and script != words[k]:  # `rewrite` knows a path only by its slashes
        script = rewrite([[script]])[0][0]
    return script.lower().endswith(".ps1") and bool(_SCRIPT.fullmatch(script)) and not _prints(words[k + 1:])


_HELPERS = frozenset({"mock", "util", "signals"})


def _code_tests(code: str) -> bool:
    """Does Python code given on a command line call unittest, pytest or doctest, or assert without writing a file?
    `assert True` counts; an edit script that asserts the text it is about to replace does not."""
    global _code_left
    tools = {"unittest", "pytest", "doctest"}
    if code == _CHECKED:
        return True
    if len(code) > _code_left or not any(word in code for word in ("assert", *tools)) or not _charge(0):
        return False
    _code_left -= len(code)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(code)
            compile(tree, "<check>", "exec", dont_inherit=True)  # a top-level `return` parses, but never runs
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    names, asserts = set(tools), False
    nodes = list(ast.walk(tree))
    for node in nodes:
        asserts = asserts or isinstance(node, ast.Assert)
        # A helper module, such as `unittest.mock` or `unittest.util`, runs no test.
        if isinstance(node, ast.ImportFrom) and node.module in tools:
            names.update(alias.asname or alias.name for alias in node.names if alias.name not in _HELPERS)
        elif isinstance(node, ast.Import):
            names.update(alias.asname for alias in node.names if alias.asname and alias.name in tools)
    for node in nodes:
        func = node.func if isinstance(node, ast.Call) else None
        if isinstance(func, ast.Attribute):  # `pytest.main()`, not `pytest.__version__.split()`
            func = func.value if isinstance(func.value, ast.Name) else None
        if isinstance(func, ast.Name) and func.id in names:
            return True
    return asserts and not _writes_files(tree, nodes)


# Calls that write, move or delete a file, by their own name, and the ones that do only as `os.` or `shutil.`.
_WRITE_CALLS = frozenset({"write_text", "write_bytes", "unlink", "rmtree", "copyfile", "copy2", "copytree", "touch",
                          "truncate", "rename", "symlink_to", "hardlink_to", "mkdir", "makedirs", "rmdir", "removedirs",
                          "renames", "make_archive", "unpack_archive", "copymode", "copystat", "chmod", "lchmod", "chown",
                          "symlink", "link", "mkfifo", "utime", "mknod", "urlretrieve", "save", "savez", "savez_compressed",
                          "savetxt", "tofile", "to_pickle", "to_feather", "to_hdf", "to_sql", "to_excel", "savefig",
                          "NamedTemporaryFile", "mkstemp", "mkdtemp", "TemporaryDirectory", "to_stata", "memmap",
                          "FileHandler", "WatchedFileHandler", "RotatingFileHandler", "TimedRotatingFileHandler", "extractall",
                          "lchown", "setxattr", "removexattr", "chflags", "lchflags", "posix_fallocate", "ftruncate",
                          "write_history_file", "append_history_file", "write_results", "dump_stats", "postscript", "writestr",
                          "writepy", "set_data", "SharedMemory", "TemporaryFile", "SpooledTemporaryFile", "copy_file",
                          "copy_tree", "remove_tree", "mkpath", "move_file", "write_file", "writedoc", "writedocs", "imwrite",
                          "imsave", "savemat", "dictConfig", "fileConfig"})
# Pandas writers that return the text when given no path.
_RETURNING_WRITERS = frozenset({"to_csv", "to_json", "to_parquet", "to_html", "to_markdown", "to_latex", "to_string", "to_xml",
                                "to_orc"})
_ASYNC_RUNS = frozenset({"create_subprocess_exec", "create_subprocess_shell"})
_MODULE_WRITES = frozenset({"replace", "remove", "move", "copy"})
# Functions that write only as part of one module: the stdlib modules that write a path they are given.
_MODULE_FUNCTIONS = {
    "os": {"write", "pwrite", "writev", "pwritev", "sendfile", "copy_file_range", "fchmod", "fchown"},
    "shutil": {"copyfileobj"},
    "py_compile": {"compile", "main"}, "compileall": {"compile_dir", "compile_file", "compile_path", "main"},
    "venv": {"create", "main", "EnvBuilder"}, "ensurepip": {"bootstrap", "main"}, "zipapp": {"create_archive", "main"},
    "mailbox": {"mbox", "Maildir", "MH", "Babyl", "MMDF"}, "runpy": {"run_path", "run_module"},
    "ctypes": {"CDLL", "PyDLL", "WinDLL", "OleDLL", "cdll", "pydll", "windll", "oledll"},
}
_ALL_WRITERS = _WRITE_CALLS | _MODULE_WRITES | {name for names in _MODULE_FUNCTIONS.values() for name in names} | {"open"}


_PATH_FIRST = frozenset({"io", "codecs", "os", "gzip", "bz2", "lzma", "tarfile", "zipfile", "builtins", "wave", "aifc", "sunau"})
_SUBPROCESS_RUNS = frozenset({"run", "call", "check_call", "check_output", "Popen", "getoutput", "getstatusoutput"})
_OS_RUNS = frozenset({"system", "popen", "execv", "execve", "execvp", "execvpe", "execl", "execle", "execlp", "execlpe",
                      "spawnv", "spawnve", "spawnvp", "spawnvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe",
                      "posix_spawn", "posix_spawnp"})
# Commands that write, move or delete files, as a Python script runs them; `sed` and `perl` only with `-i`.
_WRITERS = frozenset({"rm", "mv", "cp", "touch", "tee", "mkdir", "rmdir", "ln", "truncate", "dd", "install", "rsync",
                      "patch", "chmod", "chown", "unzip", "tar"})
_GIT_READS = frozenset({"status", "diff", "log", "show", "grep", "ls-files", "rev-parse", "blame", "branch", "describe",
                        "config", "remote", "cat-file", "merge-base", "shortlog", "--version", "version"})
# Commands that write only with a flag, as `sort -o f` or `gofmt -w`, and the flags.
_FLAG_WRITERS = {"gofmt": r"-[a-z]*w[a-z]*", "goimports": r"-[a-z]*w[a-z]*", "clang-format": r"-[a-z]*i[a-z]*",
                 "shfmt": r"-[a-z]*w[a-z]*|--write", "sort": r"-o.*|--output(?:=.*)?", "autopep8": r"-[a-z]*i[a-z]*|--in-place",
                 "yapf": r"-[a-z]*i[a-z]*|--in-place"}
_FIND_WRITES = {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"}
_GIT_CONFIG_WRITES = {"--unset", "--unset-all", "--add", "--replace-all", "--rename-section", "--remove-section", "-e",
                      "--edit"}


def _git_writes(sub: str, args: list[str]) -> bool:
    """May `git sub args` write? Only `_GIT_READS` read, and of those `branch`, `config` and `remote` only when listing or
    getting, and `diff`, `log` and `show` only without `--output`."""
    if sub not in _GIT_READS or any(a == "--output" or a.startswith("--output=") for a in args):
        return True
    named = [a for a in args if not a.startswith("-")]
    if sub == "branch":
        return (any(re.fullmatch(r"-[a-zA-Z]*[dDmMcCfut][a-zA-Z]*", a) or a.startswith(("--delete", "--move", "--copy",
                    "--force", "--set-upstream", "--unset-upstream", "--edit-description", "--track", "--no-track"))
                    for a in args) or bool(named) and not {"--list", "-l"}.intersection(args))
    if sub == "config":
        if _GIT_CONFIG_WRITES.intersection(args) or named[:1] in (["set"], ["unset"], ["rename-section"],
                                                                  ["remove-section"], ["edit"]):
            return True
        valued = sum(a in ("-f", "--file", "--blob", "--type", "--default", "--comment", "--value") for a in args)
        return not any(a.startswith("--get") or a in ("--list", "-l") for a in args) and named[:1] not in (["get"], ["list"]) \
            and len(named) - valued > 1
    if sub == "remote":
        return bool(named) and named[0] not in ("show", "get-url")
    return False


def _runs_writer(call: ast.Call, name: str) -> bool:
    """Does this call to `subprocess` or `os` function `name` run a command that may write: one named in `_WRITERS`,
    `sed -i`, a `>`, or a command it can't read, such as one held in a variable?"""
    args = call.args[1:] if name.startswith("spawn") and name != "spawn" else call.args  # `os.spawnv(mode, path, args)`
    first = args[0] if args else next((k.value for k in call.keywords if k.arg in ("args", "cmd", "command")), None)
    line = _literal(first, 0)
    elements = first.elts if isinstance(first, (ast.List, ast.Tuple)) else args if name == "create_subprocess_exec" else None
    if elements is not None:  # `asyncio.create_subprocess_exec(program, *arguments)` takes them as separate arguments
        words = [_literal(element, n) for n, element in enumerate(elements)]
        if words and words[0] and _base(words[0]) in _SHELLS:  # a script given to `-c` that it can't read may write
            words = [None if n and re.fullmatch(r"-\w*c\w*", words[n - 1] or "") and not _literal(element, 0) else word
                     for n, (word, element) in enumerate(zip(words, elements))]
        line = None if None in words else " ".join(shlex.quote(word) for word in words)
    return _line_writes(line, 0)


def _line_writes(line: str | None, depth: int) -> bool:
    """May this command line write, down to `_NESTING` shells given `-c`?"""
    if line is None or depth > _NESTING:
        return True
    if ">" in _bare(line):
        return True
    for words in _parts(line):
        k = _unwrap(words, 0)
        name, rest = (_base(words[k]), words[k + 1:]) if k < len(words) else ("", [])
        if _PYTHON.fullmatch(name) and rest[:1] == ["-m"] and len(rest) > 1:  # `python -m black .`
            name, rest = rest[1], rest[2:]
        if name == "git":
            while rest[:1] and rest[0] in ("-C", "-c"):
                rest = rest[2:]
            if not rest or _git_writes(rest[0], rest[1:]):
                return True
        elif (name in _WRITERS or name in ("sed", "gsed", "perl") and any(re.match(r"-[^-\s]*i|--in-place", w) for w in rest)
              or name == "find" and _FIND_WRITES.intersection(rest) or any(w in ("--fix", "--write") for w in rest)
              or name in _FLAG_WRITERS and any(re.fullmatch(_FLAG_WRITERS[name], w) for w in rest)
              or (name in _FORMATTERS or f"{name} {rest[0] if rest else ''}" in _FORMATTERS)
              and not _FORMAT_CHECKS.intersection(rest)):
            return True
        elif name in _SHELLS and (at := next((n for n, w in enumerate(rest[:-1]) if re.fullmatch(r"-\w*c\w*", w)), None)) is not None \
                and _line_writes(rest[at + 1], depth + 1):
            return True
    return False


def _literal(node: ast.AST | None, n: int) -> str | None:
    """The text of a string node, with `x` for each value an f-string fills in, `python` for `sys.executable`, and any
    other value as `x` past the first word; None when it can't be read."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):  # a command whose name it fills in can't be read
        text = "".join(part.value if isinstance(part, ast.Constant) else "\0" for part in node.values)
        return None if "\0" in (text.split() or [""])[0] else text.replace("\0", "x")
    if isinstance(node, ast.Attribute) and node.attr == "executable" and isinstance(node.value, ast.Name) and node.value.id == "sys":
        return "python"
    return "x" if n and node is not None else None


# What `from <module> import *` brings in that runs a program or writes.
_STAR_FUNCTIONS = {"subprocess": _SUBPROCESS_RUNS, "os": _OS_RUNS | {"replace", "remove"}, "shutil": {"move", "copy"},
                   "sqlite3": {"connect"}, "fileinput": {"input", "FileInput"}, "asyncio": _ASYNC_RUNS, "pty": {"spawn"}}
_SUBMODULES = {("asyncio", "subprocess"): "asyncio", ("dbm", "dumb"): "dbm.dumb", ("dbm", "gnu"): "dbm.gnu",
               ("dbm", "ndbm"): "dbm.ndbm", ("dbm", "sqlite3"): "dbm.sqlite3"}
_MODULE_ALIASES = {"posix": "os", "nt": "os", "_io": "io"}
_FROM_MODULES = frozenset({"pathlib", "sqlite3", "fileinput", "asyncio", "sys", "pty", "importlib", "socket", *_MODULE_FUNCTIONS,
                           *_SUBMODULES.values()})
# Modules whose own use as a value (`[os][0]`, `return os`, `f(os)`) can reach a function that writes.
_ESCAPING = _PATH_FIRST | frozenset(_MODULE_FUNCTIONS) | {"shutil", "subprocess", "shelve", "dbm", "sqlite3", "fileinput", "tempfile",
                                                          "pty", "asyncio", "importlib", "wave", "sys"}
# The modules another stdlib module brings in under their own name, or with a leading `_` (`shutil.os`, `tempfile._os`).
_REACHED = {prefix + name: _MODULE_ALIASES.get(name, name) for name in (*_ESCAPING, "sys", *_MODULE_ALIASES) for prefix in ("", "_")}
_FILE_OPENERS = frozenset({"shelve", "dbm", "dbm.dumb", "dbm.gnu", "dbm.ndbm", "dbm.sqlite3", "tarfile", "zipfile", "wave"})
_LOOKUPS = ("get", "pop", "__getitem__", "setdefault")
_INSPECTORS = frozenset({"getattr", "hasattr", "setattr", "delattr", "dir", "vars", "type", "id", "repr", "str", "print"})
_OPAQUE_NAMES = frozenset({"open", "exec", "eval", "__import__", "getattr"})  # as a value, they run whatever they are called with
_PATH_CLASSES = ("Path", "PosixPath", "WindowsPath")
_PATH_RESULTS = frozenset({"joinpath", "with_name", "with_suffix", "with_stem", "resolve", "absolute", "expanduser", "relative_to",
                           "readlink"})
_PATH_MOVES = frozenset({"replace", "copy", "move", "copy_into", "move_into"})  # a Path method; any other object's may be text
_MODE_SECOND = frozenset({"ZipFile", "PyZipFile", "TarFile", "GzipFile", "BZ2File", "LZMAFile", "FileIO", "fdopen", "gzopen",
                          "bz2open", "xzopen", "taropen"})
_MODE_TAKERS = _MODE_SECOND | {"open", "dump"}
_DBM = frozenset({"dbm", "dbm.dumb", "dbm.gnu", "dbm.ndbm", "dbm.sqlite3"})
_STREAMS = frozenset({"stdout", "stderr", "stdin", "__stdout__", "__stderr__"})
# Calls that run the code in a string they are given, as `exec` does.
_RUN_METHODS = frozenset({"run", "runctx", "runeval", "runcall", "runfunc", "runsource", "runcode", "push"})
_RUN_MODULES = frozenset({"trace", "cProfile", "profile", "bdb", "pdb", "code"})
_CODE_RUNNERS = {"timeit": {"timeit", "repeat", "Timer"}, "cProfile": {"run", "runctx"}, "profile": {"run", "runctx"},
                 "pdb": {"run", "runeval", "runctx"}}


def _bound_names(target: ast.AST) -> list[str]:
    """Each name an assignment, loop or `with` target binds: `a`, `(a, b)`, `[a, *b]`."""
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        return [name for element in target.elts for name in _bound_names(element)]
    return _bound_names(target.value) if isinstance(target, ast.Starred) else []


def _values_held(value: ast.AST) -> list[ast.AST]:
    """Each value an expression may be: an item of a list, tuple or set, either side of a conditional, `or` or `:=`."""
    if isinstance(value, (ast.Tuple, ast.List, ast.Set)):
        return [held for element in value.elts for held in _values_held(element)]
    if isinstance(value, ast.IfExp):
        return [*_values_held(value.body), *_values_held(value.orelse)]
    if isinstance(value, ast.BoolOp):
        return [held for part in value.values for held in _values_held(part)]
    return _values_held(value.value) if isinstance(value, (ast.Starred, ast.NamedExpr)) else [value]


def _module_name(name: str) -> str:
    """The module a dotted import name stands for, as its functions are called: `asyncio.subprocess` holds `asyncio`'s."""
    name = _MODULE_ALIASES.get(name, name)
    return "asyncio" if name == "asyncio.subprocess" else name


def _writes_named(module: str, name: str) -> bool:
    """Does this function write: one in `_WRITE_CALLS` under any name, or one `_MODULE_WRITES` and `_MODULE_FUNCTIONS` give
    only in its module? `module` is "" when none is known."""
    return name in _WRITE_CALLS or name in _MODULE_WRITES and module in ("os", "shutil") or name in _MODULE_FUNCTIONS.get(module, ())


def _runs_by_name(module: str, name: str) -> bool:
    """Is this a function that runs a command: `subprocess.run`, `os.system`, `pty.spawn`?"""
    return (module == "subprocess" and name in _SUBPROCESS_RUNS or module == "os" and name in _OS_RUNS
            or module == "asyncio" and name in _ASYNC_RUNS or module == "pty" and name == "spawn")


def _opens_archive(node: ast.AST, modules: dict[str, str], names: dict[str, tuple[str, str]]) -> bool:
    """Is this a call that opens a tar or zip file: `tarfile.open(p)`, `zf.ZipFile(p)`, `ZipFile(p)`?"""
    node = node.value if isinstance(node, ast.NamedExpr) else node
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute):
        return (func.attr in ("open", "ZipFile", "PyZipFile", "TarFile") and isinstance(func.value, ast.Name)
                and modules.get(func.value.id) in ("tarfile", "zipfile"))
    found = names.get(func.id, ("", func.id)) if isinstance(func, ast.Name) else ("", "")
    return found[1] in ("ZipFile", "PyZipFile", "TarFile") or found == ("tarfile", "open")


def _is_stream(receiver: ast.AST, sinks: set[str]) -> bool:
    """Does `receiver.write(...)` take data: `sys.stdout`, a pipe's `stdin`, a `StringIO`?"""
    while isinstance(receiver, ast.Attribute) and receiver.attr == "buffer":
        receiver = receiver.value
    if isinstance(receiver, ast.Call):
        func = receiver.func
        return (func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else "") in (
            "StringIO", "BytesIO")
    return (receiver.attr in _STREAMS if isinstance(receiver, ast.Attribute)
            else isinstance(receiver, ast.Name) and (receiver.id in sinks or receiver.id in ("stdout", "stderr")))


def _writes_a_path(call: ast.Call, receiver: ast.AST, sinks: set[str]) -> bool:
    """Does `receiver.write(...)` take a path, as ElementTree's `write("a.xml")` and `ZipFile.write(path, name)` do? A lone
    text with a blank in it, a stream and a `StringIO` take data; an argument that can't be read is taken for a path."""
    if _is_stream(receiver, sinks):
        return False
    if len(call.args) != 1 or call.keywords:
        return True
    arg = call.args[0]
    if isinstance(arg, ast.JoinedStr):
        arg = arg.values[0] if arg.values else ast.Constant("")
    if isinstance(arg, ast.Constant):
        return isinstance(arg.value, str) and bool(arg.value) and not any(c.isspace() for c in arg.value)
    return True


def _runs_strings(call: ast.Call, module: str) -> bool:
    """May the code in the strings this `exec`-like call is given write? A lambda is read where it stands; any other
    argument that is not a string it can read may."""
    given = call.args[:2] if module == "timeit" else call.args[:1]
    given = [*given, *(k.value for k in call.keywords if k.arg in ("stmt", "setup", "statement", "cmd", "command", None))]
    for arg in given:
        if isinstance(arg, ast.Lambda) or isinstance(arg, ast.Constant) and not isinstance(arg.value, str):
            continue
        if not isinstance(arg, ast.Constant) or _code_writes(arg.value):
            return True
    return False


def _code_writes(code: str) -> bool:
    """Does the code in this string write, or fail to parse?"""
    try:
        return _writes_files(ast.parse(code))
    except (SyntaxError, ValueError, MemoryError):
        return True


def _picks_writer(call: ast.Call, name: str) -> bool:
    """Does `attrgetter(...)` or `methodcaller(...)` pick a name that may write, or one it can't read?"""
    picks = call.args[:1] if name == "methodcaller" else call.args
    return any(not (isinstance(pick, ast.Constant) and isinstance(pick.value, str))
               or any(part in _ALL_WRITERS for part in pick.value.split(".")) for pick in picks)


def _writes_files(tree: ast.AST, nodes: list[ast.AST] | None = None) -> bool:
    """Does this code write, move or delete a file: `open` in a mode that writes, or a mode it can't read,
    `Path.write_text`, `os.replace`, `shutil.move`, also under another name (`import subprocess as sp`,
    `from os import remove`), passed as a value (`map(os.remove, ...)`) or reached by name (`getattr(os, "remove")`)?"""
    nodes = list(ast.walk(tree)) if nodes is None else nodes
    modules = {name: name for name in ("shutil", "subprocess", "shelve", "dbm", "sys", *_PATH_FIRST)}  # each name the code calls a module by
    modules["__builtins__"] = "builtins"
    settled = False  # set once the names are known, from when the answers can be kept
    module_cache: dict[int, str | None] = {}
    path_cache: dict[int, bool] = {}
    names: dict[str, tuple[str, str]] = {}  # each name it calls a module's function by
    stars: set[str] = set()  # each module imported with `*`
    paths: set[str] = set()  # each name given a path
    archives: set[str] = set()  # each name given a tar or zip file
    sinks: set[str] = set()  # each name given a `StringIO` or `BytesIO`
    binds: list[tuple[list[str], ast.AST]] = []  # each name bound by an assignment, loop, `with`, `:=` or default, and its value
    for node in nodes:
        if isinstance(node, ast.Import):
            modules.update((alias.asname or alias.name.partition(".")[0],
                            _module_name(alias.name if alias.asname else alias.name.partition(".")[0])) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and ((root := _module_name(node.module or "")) in _FROM_MODULES
                                                   or root in modules.values()):
            names.update((alias.asname or alias.name, (root, alias.name)) for alias in node.names)
            stars.update(root for alias in node.names if alias.name == "*")
            modules.update((alias.asname or alias.name, _SUBMODULES[root, alias.name]) for alias in node.names
                           if (root, alias.name) in _SUBMODULES)
        elif isinstance(node, ast.Assign):
            binds.append(([name for target in node.targets for name in _bound_names(target)], node.value))
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            binds.append((_bound_names(node.target), node.value))
        elif isinstance(node, ast.NamedExpr):
            binds.append(([node.target.id], node.value))
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            binds.append((_bound_names(node.target), node.iter))
        elif isinstance(node, ast.withitem) and node.optional_vars is not None:
            binds.append((_bound_names(node.optional_vars), node.context_expr))
        elif isinstance(node, ast.arguments):
            positional = [*getattr(node, "posonlyargs", []), *node.args]
            binds.extend(([arg.arg], value) for arg, value in zip(positional[len(positional) - len(node.defaults):], node.defaults))
            binds.extend(([arg.arg], value) for arg, value in zip(node.kwonlyargs, node.kw_defaults) if value is not None)

    def key_of(node: ast.AST) -> str | None:
        """The string a subscript or an argument holds; None when it can't be read."""
        node = node.slice if isinstance(node, ast.Subscript) else node
        node = node.value if isinstance(node, getattr(ast, "Index", ())) else node  # `os.__dict__["remove"]` before 3.9
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    def space_of(expr: ast.AST) -> str | None:
        """The namespace an expression is: a module's name for `os.__dict__` and `vars(os)`, "?" for a module it can't read,
        `<scope>` for `globals()` and `<modules>` for `sys.modules`; None for any other expression."""
        if isinstance(expr, ast.Attribute):
            if expr.attr == "__dict__":
                module = module_of(expr.value)
                return None if module is None else module or "?"
            return "<modules>" if expr.attr == "modules" and module_of(expr.value) == "sys" else None
        if isinstance(expr, ast.Name):
            return "builtins" if expr.id == "__builtins__" else "<modules>" if names.get(expr.id) == ("sys", "modules") else None
        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name):
            if expr.func.id == "vars" and len(expr.args) == 1 and not expr.keywords:
                module = module_of(expr.args[0])
                return None if module is None else module or "?"
            if expr.func.id in ("globals", "locals", "vars") and not expr.args:
                return "<scope>"
        return None

    def lookup(expr: ast.AST) -> tuple[str, str | None] | None:
        """The namespace and the key when this looks a name up in one: `vars(os)["remove"]`, `os.__dict__.get("remove")`,
        `sys.modules["os"]`, `globals()["f"]`; the key is None when it can't be read."""
        if isinstance(expr, ast.Subscript):
            space, key = expr.value, key_of(expr)
        elif isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr in _LOOKUPS and expr.args:
            space, key = expr.func.value, key_of(expr.args[0])
        else:
            return None
        found = space_of(space)
        return None if found is None else (found, key)

    def module_of(expr: ast.AST | None) -> str | None:
        """The module an expression names: `os`, `__import__("os")`, `sys.modules["os"]` or `asyncio.subprocess`; "" for
        an import it can't read. Once the names are settled, each expression is read once."""
        if isinstance(expr, ast.Name):
            return modules.get(expr.id)
        if settled and id(expr) in module_cache:
            return module_cache[id(expr)]
        found = module_read(expr)
        if settled:
            module_cache[id(expr)] = found
        return found

    def module_read(expr: ast.AST | None) -> str | None:
        if isinstance(expr, (ast.Call, ast.Subscript)):
            found = lookup(expr)
            if found is None:
                return _imported(expr, names) if isinstance(expr, ast.Call) else None
            space, key = found
            if space == "<modules>":
                return _module_name(key.partition(".")[0]) if key else ""
            return (modules.get(key) if key else "") if space == "<scope>" else None
        if isinstance(expr, ast.Attribute):
            found = _SUBMODULES.get((module_of(expr.value), expr.attr)) or _REACHED.get(expr.attr)  # `shutil.os`
            return found if found is not None else modules.get(expr.attr) if expr.attr in aliased else None  # `C.o`
        return None

    def reach(expr: ast.AST) -> tuple[str, str] | None:
        """The (module, name) a function expression names, ("", name) when it names no module, and None when the module or
        the name can't be read."""
        if isinstance(expr, ast.Name):
            if expr.id in names:
                return names[expr.id]
            return next(((mod, expr.id) for mod in star_order if expr.id in _STAR_FUNCTIONS.get(mod, ())
                         or expr.id in _MODULE_FUNCTIONS.get(mod, ())), ("", expr.id))
        if isinstance(expr, ast.Attribute):
            module = module_of(expr.value)
            if module is None:  # a class attribute: `class C: run = subprocess.run`, `C.run`
                return names[expr.attr] if expr.attr in aliased and expr.attr in names else ("", expr.attr)
            return (module, expr.attr) if module else None
        if isinstance(expr, ast.Call):
            func, target, attr = expr.func, None, None
            if isinstance(func, ast.Name) and func.id == "getattr" and len(expr.args) > 1:
                target, attr = expr.args[:2]  # `getattr(os, "remove")`
            elif isinstance(func, ast.Attribute) and func.attr in ("__getattribute__", "__getattr__") and expr.args:
                target, attr = func.value, expr.args[0]  # `os.__getattribute__("remove")`
            if target is not None:
                module, name = module_of(target), key_of(attr) or ""
                return ("", name) if module is None else (module, name) if module and name else None
            if (isinstance(func, ast.Name) and func.id or isinstance(func, ast.Attribute) and func.attr) == "resolve_name":
                text = key_of(expr.args[0]) if expr.args else None  # `pkgutil.resolve_name("os:remove")`
                if text is None:
                    return None
                module, _, name = text.replace(":", ".").rpartition(".")
                return (_module_name(module.partition(".")[0]), name)
        if isinstance(expr, (ast.Call, ast.Subscript)) and (found := lookup(expr)) is not None:
            space, key = found
            if space == "<modules>":
                return ("", "")
            if key is None or space == "?":
                return None
            return names.get(key, ("", key)) if space == "<scope>" else (space, key)
        return ("", "")

    def path_class(expr: ast.AST) -> bool:
        if isinstance(expr, ast.Name):
            return expr.id in _PATH_CLASSES or names.get(expr.id, ("", ""))[1] in _PATH_CLASSES
        return isinstance(expr, ast.Attribute) and expr.attr in _PATH_CLASSES

    def pathy(expr: ast.AST) -> bool:
        """Is this a path: a call to `Path`, a name given one, or one made from a path by `/`, `.parent` or `.with_name()`?"""
        if isinstance(expr, ast.Name):
            return expr.id in paths
        if settled and id(expr) in path_cache:
            return path_cache[id(expr)]
        found = path_read(expr)
        if settled:
            path_cache[id(expr)] = found
        return found

    def path_read(expr: ast.AST) -> bool:
        if isinstance(expr, ast.BinOp):
            return isinstance(expr.op, ast.Div) and (pathy(expr.left) or pathy(expr.right))
        if isinstance(expr, ast.Subscript):
            return pathy(expr.value)
        if isinstance(expr, ast.Attribute):
            return expr.attr in ("parent", "parents") and pathy(expr.value) or expr.attr in paths  # `C.p` for `class C: p = Path("x")`
        if isinstance(expr, ast.NamedExpr):
            return pathy(expr.value)
        if isinstance(expr, ast.Call):
            func = expr.func
            return path_class(func) or isinstance(func, ast.Attribute) and (
                func.attr in ("cwd", "home") and path_class(func.value) or func.attr in _PATH_RESULTS and pathy(func.value))
        return False

    aliased = {name for targets, _ in binds for name in targets}  # each name that may be a class attribute
    for _ in range(3):  # `o = os`, `run = subprocess.run`, `f = getattr(os, "remove")`, `m = importlib.import_module("os")`
        for targets, bound_value in binds:
            for value in _values_held(bound_value):
                if pathy(value):
                    paths.update(targets)
                if _opens_archive(value, modules, names):
                    archives.update(targets)
                if isinstance(value, ast.Call) and _is_stream(value, sinks):
                    sinks.update(targets)
                if isinstance(value, ast.Name) and value.id in names:
                    names.update((target, names[value.id]) for target in targets)
                elif isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name) and (module := modules.get(value.value.id)):
                    names.update((target, (module, value.attr)) for target in targets)
                    modules.update((target, _SUBMODULES[module, value.attr]) for target in targets if (module, value.attr) in _SUBMODULES)
                elif isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "getattr" and len(value.args) > 1:
                    attr = value.args[1]
                    if module_of(value.args[0]) and isinstance(attr, ast.Constant) and isinstance(attr.value, str):
                        names.update((target, (module_of(value.args[0]), attr.value)) for target in targets)
                if not isinstance(value, ast.Name) or value.id not in names:
                    if (module := module_of(value)) is not None:
                        modules.update((target, module) for target in targets)

    settled = True
    star_order = sorted(stars)
    sockets = "socket" in modules.values() or any(found[0] == "socket" for found in names.values())
    callees: set[int] = set()  # each function a call names
    harmless: set[int] = set()  # each value only bound to a name or left as a statement
    keyed: set[int] = set()  # each namespace the code looks a name up in
    held: set[int] = set()  # each module the code takes an attribute of, inspects or compares
    passed: set[int] = set()  # each value handed on: an argument, an item of a list, a returned value
    for node in nodes:
        if isinstance(node, ast.Call):
            callees.add(id(node.func))
            passed.update(id(arg.value if isinstance(arg, ast.Starred) else arg) for arg in node.args)
            passed.update(id(k.value) for k in node.keywords)
            if isinstance(node.func, ast.Name) and node.func.id in _INSPECTORS and node.args:
                held.add(id(node.args[0]))
            if isinstance(node.func, ast.Attribute) and node.func.attr in _LOOKUPS:
                keyed.add(id(node.func.value))
        elif isinstance(node, ast.Attribute):
            held.add(id(node.value))
        elif isinstance(node, ast.Subscript):
            keyed.add(id(node.value))
        elif isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            passed.update(id(item) for item in node.elts)
        elif isinstance(node, ast.Dict):
            passed.update(id(item) for item in node.values)
        elif isinstance(node, (ast.Return, ast.Lambda)):
            passed.add(id(node.value if isinstance(node, ast.Return) else node.body))
        elif isinstance(node, ast.Compare):
            held.update(id(part) for part in (node.left, *node.comparators))
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets) or isinstance(node, ast.Expr) or (
                isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None):
            harmless.add(id(node.value))

    used, bound = keyed | held, held | harmless

    def is_writer(module: str, name: str, node: ast.AST) -> bool:
        """Does an expression for this function, not called where it stands, hand a write to whatever takes it?"""
        return (_writes_named(module, name) or _runs_by_name(module, name) and id(node) in passed
                or name == "open" and (module in _PATH_FIRST or module in _FILE_OPENERS)
                or name == "__dict__" and (module in _ESCAPING or module == "?") and id(node) not in keyed
                or (module, name) in (("importlib", "import_module"), ("sys", "modules")) and id(node) not in used)

    for node in nodes:  # a write function used as a value: `map(os.remove, ...)`, `partial(os.system, ...)`
        if isinstance(getattr(node, "ctx", None), (ast.Store, ast.Del)) or id(node) in callees:
            continue
        if isinstance(node, ast.Name):
            found = names.get(node.id) or ("", "")
            if node.id in _OPAQUE_NAMES and node.id not in names or is_writer(*found, node):
                return True
            if modules.get(node.id) in _ESCAPING and id(node) not in bound:  # `[os][0].remove`, `return os`
                return True
        elif isinstance(node, ast.Attribute):
            module = module_of(node.value)
            if module is None:
                if (pathy(node.value) or path_class(node.value)) and (node.attr in _WRITE_CALLS or node.attr in _PATH_MOVES):
                    return True  # `map(Path.unlink, ...)`
            elif not module or is_writer(module, node.attr, node):
                return True
            if module_of(node) in _ESCAPING and id(node) not in bound:  # `f(shutil.os)`, `for o in (shutil.os,)`
                return True
        elif isinstance(node, (ast.Call, ast.Subscript)):
            found = reach(node)
            if found is None or is_writer(*found, node):
                return True
            if module_of(node) in _ESCAPING | {""} and id(node) not in bound:  # `for o in (__import__("os"),)`
                return True
            space = space_of(node)
            if space is not None and id(node) not in used and (space in _ESCAPING or space in ("?", "<scope>")):
                return True  # `d = vars(os)`, `d = globals()`
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        found = reach(func)
        if found is None:
            return True
        module, name = found
        if name in ("exec", "eval") and module in ("", "builtins") and _runs_code(node, name):
            return True
        if _writes_named(module, name):
            return True
        if name in ("attrgetter", "methodcaller") and _picks_writer(node, name):
            return True
        if name in _CODE_RUNNERS.get(module, ()) and _runs_strings(node, module):
            return True
        if name in _RUN_METHODS and isinstance(func, ast.Attribute) and _RUN_MODULES.intersection(modules.values()) and _runs_strings(node, ""):
            return True  # `trace.Trace().run(code)`, `cProfile.Profile().run(code)`, `code.InteractiveInterpreter().runsource(code)`
        if module in ("cProfile", "profile") and name in ("run", "runctx"):  # the file the profile is saved to
            at = 1 if name == "run" else 3
            if any(isinstance(arg, ast.Starred) for arg in node.args) or any(
                    not (isinstance(arg, ast.Constant) and arg.value is None) for arg in [
                        *node.args[at:at + 1], *(k.value for k in node.keywords if k.arg in ("filename", None))]):
                return True
        if name == "basicConfig" and any(k.arg in ("filename", None) and not (
                isinstance(k.value, ast.Constant) and k.value.value is None) for k in node.keywords):
            return True
        if name in _RETURNING_WRITERS and (node.args and not (isinstance(node.args[0], ast.Constant) and node.args[0].value is None)
                                           or any(k.arg in ("path", "path_or_buf", "path_or_buffer", "buf", None) for k in node.keywords)):
            return True  # the text comes back when there is no path
        if name in _PATH_MOVES and isinstance(func, ast.Attribute) and pathy(func.value):
            return True  # `Path("a").replace("b")`; a plain string's `replace` writes nothing
        if name == "write" and isinstance(func, ast.Attribute) and not module and _writes_a_path(node, func.value, sinks):
            return True
        if name == "bind" and sockets and isinstance(func, ast.Attribute) and not (
                len(node.args) == 1 and not node.keywords and isinstance(node.args[0], ast.Tuple)):
            return True  # a unix socket makes a file at the path; an `(address, port)` tuple makes none
        if module == "sqlite3" and name == "connect" and not (
                node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == ":memory:"):
            return True
        if name in ("input", "FileInput") and module == "fileinput" and (any(isinstance(arg, ast.Starred) for arg in node.args) or any(
                not (isinstance(flag, ast.Constant) and not flag.value)
                for flag in [*node.args[1:2], *(k.value for k in node.keywords if k.arg in ("inplace", None))])):
            return True
        if name in _MODE_TAKERS and (any(isinstance(arg, ast.Starred) for arg in node.args) or any(k.arg is None for k in node.keywords)):
            return True  # the mode or the path may be in the arguments it can't read
        if name in _MODE_SECOND:
            modes = [*node.args[1:2], *(k.value for k in node.keywords if k.arg == "mode")]
            if any(not isinstance(mode, ast.Constant) or isinstance(mode.value, str) and set(mode.value) & set("wax+")
                   for mode in modes):
                return True
        if (module == "subprocess" and name in _SUBPROCESS_RUNS or module == "os" and name in _OS_RUNS
                or module == "asyncio" and name in _ASYNC_RUNS or module == "pty" and name == "spawn"
                or not module and isinstance(func, ast.Name) and name in _SUBPROCESS_RUNS - {"run", "call"}) \
                and _runs_writer(node, name):
            return True
        if name == "open" and module == "shelve":
            return True  # it creates the file
        if name == "open" and module in _DBM:
            if any(isinstance(arg, ast.Starred) for arg in node.args) or any(
                    not (isinstance(flag, ast.Constant) and flag.value == "r")
                    for flag in [*node.args[1:2], *(k.value for k in node.keywords if k.arg in ("flag", None))]):
                return True  # `w`, `c`, `n` and any flag it can't read
            if module == "dbm.dumb" and len(node.args) < 2 and not any(k.arg == "flag" for k in node.keywords):
                return True  # its flag defaults to `c`, which creates the file
            continue  # the flag defaults to `r`, which reads; the file name is no mode
        if name == "dump" and isinstance(func, ast.Attribute) and (
                not module and len(node.args) == 1 and not node.keywords
                or len(node.args) > 1 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str)):
            return True  # `array.dump("f")` and `joblib.dump(x, "f")` take a path; `yaml.dump(data)` returns text
        if name == "extract" and isinstance(func, ast.Attribute) and (
                isinstance(func.value, ast.Name) and func.value.id in archives
                or isinstance(func.value, ast.Attribute) and func.value.attr in archives or _opens_archive(func.value, modules, names)):
            return True  # a member of a tar or zip file, written to disk
        if name == "open":  # `Path.open(mode)` takes no path; `open`, `io.open`, `os.open` and the like take it first
            owner = func.value.attr if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Attribute) else (
                func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else "")
            first = isinstance(func, ast.Name) or module in _PATH_FIRST or owner in ("TarFile", "ZipFile", "FileIO")
            modes = [*node.args[1 if first else 0:][:1], *(k.value for k in node.keywords if k.arg in ("mode", "flags"))]
            if any(not isinstance(mode, ast.Constant) or isinstance(mode.value, str) and set(mode.value) & set("wax+")
                   for mode in modes):
                return True
    return False


def _imported(call: ast.Call, names: dict[str, tuple[str, str]]) -> str | None:
    """The module a call to `__import__` or `import_module` names, `""` when it names none it can read, and None for
    any other call."""
    func = call.func
    name = (names.get(func.id, ("", func.id))[1] if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute)
            else "")
    if name not in ("__import__", "import_module"):
        return None
    first = call.args[0] if call.args else None
    return _module_name(first.value.partition(".")[0]) if isinstance(first, ast.Constant) and isinstance(first.value, str) else ""


def _runs_code(call: ast.Call, name: str) -> bool:
    """May this `exec` or `eval` run code that writes: any but a string it reads, whose own code writes nothing?"""
    first = call.args[0] if call.args else None
    if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
        return True
    try:
        return _writes_files(ast.parse(first.value, mode="eval" if name == "eval" else "exec"))
    except (SyntaxError, ValueError, MemoryError):
        return True


def _unquoted(lines: list[str]) -> str | None:
    """An unquoted heredoc's body as bash passes it on: `\\\\`, `\\$` and a backslash before a backtick become their
    second character and a backslash-newline goes. None when a backtick, `$(` or `${` is left, whose output is
    unknown; a `$name` is kept, as expanding one almost never breaks the code."""
    body = "\n".join(lines)
    if any(not m[1] for m in _BASH_ESCAPE.finditer(body)):
        return None
    return _BASH_ESCAPE.sub(lambda m: m[1].strip("\n"), body)


def _feeds_python(line: str, start: int, end: int) -> bool:
    """Does the heredoc at `line[start:end]` reach a Python that runs it, directly or through `cat <<EOF | python3`?"""
    before, after = _without_fd_redirects(line[:start]), _without_fd_redirects(line[end:])
    parts = _parts(before + " \0 " + after)
    at = next((n for n, words in enumerate(parts) if "\0" in words), None)
    if at is None:  # inside an open quote, as in `-m "$(cat <<EOF`
        return False
    words = [word for word in parts[at] if word != "\0"]
    if _redirects_input(after):  # a later input redirect wins over the heredoc
        return False
    # zsh reads a pipe into it first, then the heredoc; a pipe into a `{ ...; }` group feeds the group instead.
    if re.search(r"(?<!\|)\|(?!\|)&?(?!\s*\{\s)[^;&|()\n]*$", _bare(before)):
        return False
    # Any redirect between the heredoc and the pipe, or `>` before it, takes cat's input or output elsewhere.
    opens = "{" if words[:1] == ["{"] else "(" if re.search(r"(?<![$<>])\([^;&|()\n]*$", before) else ""
    if re.search(r"\(\s*\)\s*[({][^;&|()\n]*$", before):  # `f() ( cat <<EOF )` only defines a function, `x=() (` is an error
        opens = ""
    pipe = _CAT_PIPE.match(after)
    group = pipe and pipe[1] and pipe[1][-1]
    cat = words[group == "}":]
    cat = cat[_find(cat, 0, 0, _known):]
    if (pipe and cat in (["cat"], ["cat", "-"]) and (not group or group == {"(": ")", "{": "}"}.get(opens))
            and ">" not in re.split(r"[;&|()\n]", before)[-1]):
        n = at + 1 + (group == "}") + pipe[2].count("|")
        words = parts[n] if n < len(parts) and not _redirects_input(after[pipe.end():]) else []
    return bool(words) and _reads_code(words)


def _redirects_input(text: str) -> bool:
    """Does the simple command that goes on in `text` take its input from a redirect: `<in`, `0<in`, `<&3` (read as
    `<_`) or `<<<x`? A quoted or escaped `<`, one inside a substitution, `3<in`, `{fd}<in` and `<(...)` are none."""
    if "<" not in text:
        return False
    rest = re.split(r"[;|)\n]|(?<![<>])&", re.sub(r"\\.", "_", _bare(text, nested=False), flags=re.S))[0]
    return any(not fd or not fd.strip("0") for fd in _INPUT_REDIRECT.findall(rest))


def _without_fd_redirects(text: str) -> str:
    """`text` with `2>&1`, `3<&0`, `3>&-` and `2>log` blanked, and `>&2`, `<&3` and `&>log` read as `> file` and
    `< file`, since `_parts` splits at the `&` and keeps the `2` of `2>log` as a word."""
    text = _FD_DUP.sub(lambda m: f" {m[2]}_ " if m[1] in ("", "1" if m[2] == ">" else "0") else " ", text)
    return _FD_FILE.sub(lambda m: "" if m[0] == "&" else " ", text)


def _reads_code(words: list[str]) -> bool:
    """Does this command run Python on the code its standard input holds, as `python3 - <<EOF` does?"""
    j = _unwrap(words, _find(words, 0, 0, _known))
    if j >= len(words) or not _PYTHON.fullmatch(_base(words[j])):
        return False
    for word in words[j + 1:]:
        if word == "-":
            return True
        if not word.startswith("-") or word[-1] in "cmWX":  # code, a module, a script, or a flag that takes a value
            return False
    return True


def _powershell_line(words: list[str], k: int) -> tuple[int, bool]:
    """The index where the command text of `pwsh` or `powershell` starts and False, that of the script `-File` names and True,
    or the end when it runs neither."""
    while k < len(words) and words[k].startswith("-"):
        flag = words[k][1:].lower()
        if flag and "command".startswith(flag):
            return k + 1, False
        if flag and "file".startswith(flag):
            return k + 1, True
        if flag in _POWERSHELL_STOPS or flag and "encodedcommand".startswith(flag):
            return len(words), False
        k += 1 + (flag in _POWERSHELL_VALUES)
    return len(words), False


def _after_flags(words: list[str], k: int, name: str) -> int:
    """The index of the task or tool after the flags that follow `run` or `exec`, where `--` ends them."""
    while k < len(words) and words[k].startswith("-") and len(words[k]) > 1:
        if words[k] == "--":
            return k + 1
        k += 1 + (words[k] in _VALUE_FLAGS[name])
    return k


def _package_task(words: list[str], i: int, name: str) -> int | None:
    """The index of the task or command an npm, pnpm, yarn or bun command runs, or None when it runs neither."""
    k = i + 1
    while k < len(words):
        word = words[k]
        if word.startswith("-") and len(word) > 1:
            k += 1 + (word in _VALUE_FLAGS[name])
        elif word == "workspace":
            k += 2
        elif word in ("run", "run-script", "exec", "dlx", "x"):
            return _after_flags(words, k + 1, name)
        elif _TASK.fullmatch(word) or word == "t" or name != "npm":
            return k  # yarn, pnpm and bun also run a tool by its name
        else:
            return None
    return None


def _prints(args: list[str]) -> bool:
    """Only a version, help or the list of tests: `--version`, `--help`, `--collect-only`."""
    return any(arg.partition("=")[0] in _ONLY_PRINTS for arg in args)


def _lists(words: list[str], i: int, name: str) -> bool:
    """Does the check tool at `words[i]` only list, print or tidy, by a subcommand or one of its own flags?"""
    if name in _NOT_CHECKS:
        subs, values = _NOT_CHECKS[name]
        k = _find(words, i + 1, 0, _known, values)
        if k < len(words) and words[k] in subs:
            return True
    args = words[i + 1:]
    if name in ("tox", "nox", "task", "composer") and "--" in args:  # what follows `--` goes to the program they start
        args = args[:args.index("--")]
    flags = _ONLY_LISTS.get(name)
    return bool(flags) and any(re.fullmatch(flags, w) or re.fullmatch(flags, f"{w} {after}")
                               for w, after in zip(args, [*args[1:], ""])) or name in ("gradle", "gradlew") and _skips_tests(args)


def _skips_tests(args: list[str]) -> bool:
    """Does this Gradle run exclude `test` or `check` with no other test task named, as `build -x test` does? A task
    named beside it, as in `test -x check`, still runs."""
    excluded, named, k = set(), [], 0
    while k < len(args):
        if args[k] in ("-x", "--exclude-task") and k + 1 < len(args):
            excluded.add(args[k + 1])
            k += 1
        elif args[k].startswith("--exclude-task="):
            excluded.add(args[k].partition("=")[2])
        elif not args[k].startswith("-"):
            named.append(args[k])
        k += 1
    return bool(excluded & {"test", "check"}) and not any(
        _test_task(task.rpartition(":")[2]) and task not in excluded for task in named)


def _test_task(name: str) -> bool:
    """Is this Gradle task name, past any project path, a test task: `test`, `testDebug`, `integrationTest`?"""
    return bool(re.fullmatch(r"\w+", name)) and (name.startswith("test") or "Test" in name)


def _noexec(words: list[str], i: int) -> bool:
    """Do the shell flags after `words[i]` read commands without running them: `-n`, `-o noexec`?"""
    for k in range(i + 1, len(words)):
        flag, short = words[k], words[k].startswith("-") and not words[k].startswith("--")
        if flag == "--":  # what follows is the script's arguments, or with `set` the positional ones
            return False
        if short and "n" in flag or flag == "noexec" and re.fullmatch(r"-\w*o", words[k - 1]):
            return True
        if short and "c" in flag or not flag.startswith(("-", "+")) and not re.fullmatch(r"[-+]\w*[oO]", words[k - 1]):
            return False
    return False


# The `set -o` names both bash 3.2 (macOS's /bin/bash) and bash 5.3 take, and the ones dash, zsh and ksh take as well;
# a shell given a name it lacks runs nothing.
_BASH_SET = frozenset({
    "allexport", "braceexpand", "emacs", "errexit", "errtrace", "functrace", "hashall", "histexpand", "history",
    "ignoreeof", "interactive-comments", "keyword", "monitor", "noclobber", "noglob", "nolog", "notify", "nounset",
    "physical", "pipefail", "posix", "privileged", "verbose", "vi", "xtrace"})
_SHELL_SET = frozenset({
    "allexport", "emacs", "errexit", "ignoreeof", "monitor", "noclobber", "noglob", "nolog", "notify", "nounset",
    "verbose", "vi", "xtrace"})

# Every option zsh 5.9 and ksh93u+ list (`${(k)options}`, `set -o`). Each shell takes any of them as `-o name` or
# `--name`, or with `no` before it, and runs a `-c` string after, except with `exec` off or `restricted` on.
_ZSH_NAMES = frozenset("""
    aliases aliasfuncdef allexport alwayslastprompt alwaystoend appendcreate appendhistory autocd autocontinue
    autolist automenu autonamedirs autoparamkeys autoparamslash autopushd autoremoveslash autoresume badpattern
    banghist bareglobqual bashautolist bashrematch beep bgnice braceccl braceexpand bsdecho caseglob casematch
    casepaths cbases cdablevars cdsilent chasedots chaselinks checkjobs checkrunningjobs clobber clobberempty
    combiningchars completealiases completeinword continueonerror correct correctall cprecedences cshjunkiehistory
    cshjunkieloops cshjunkiequotes cshnullcmd cshnullglob debugbeforecmd dotglob dvorak emacs equals errexit
    errreturn evallineno exec extendedglob extendedhistory flowcontrol forcefloat functionargzero glob globalexport
    globalrcs globassign globcomplete globdots globstarshort globsubst hashall hashcmds hashdirs hashexecutablesonly
    hashlistall histallowclobber histappend histbeep histexpand histexpiredupsfirst histfcntllock histfindnodups
    histignorealldups histignoredups histignorespace histlexwords histnofunctions histnostore histreduceblanks
    histsavebycopy histsavenodups histsubstpattern histverify hup ignorebraces ignoreclosebraces ignoreeof
    incappendhistory incappendhistorytime interactive interactivecomments ksharrays kshautoload kshglob
    kshoptionprint kshtypeset kshzerosubscript listambiguous listbeep listpacked listrowsfirst listtypes localloops
    localoptions localpatterns localtraps log login longlistjobs magicequalsubst mailwarn mailwarning markdirs
    menucomplete monitor multibyte multifuncdef multios nomatch notify nullglob numericglobsort octalzeroes onecmd
    overstrike pathdirs pathscript physical pipefail posixaliases posixargzero posixbuiltins posixcd
    posixidentifiers posixjobs posixstrings posixtraps printeightbit printexitvalue privileged promptbang promptcr
    promptpercent promptsp promptsubst promptvars pushdignoredups pushdminus pushdsilent pushdtohome rcexpandparam
    rcquotes rcs recexact rematchpcre restricted rmstarsilent rmstarwait sharehistory shfileexpansion shglob
    shinstdin shnullcmd shoptionletters shortloops shortrepeat shwordsplit singlecommand singlelinezle sourcetrace
    stdin sunkeyboardhack trackall transientrprompt trapsasync typesetsilent typesettounset unset verbose vi
    warncreateglobal warnnestedvar xtrace zle
""".split())
_KSH_NAMES = frozenset("""
    allexport bgnice braceexpand clobber emacs errexit exec glob globstar gmacs histexpand ignoreeof interactive
    keyword letoctal log login_shell markdirs monitor multiline notify pipefail privileged rc restricted showme
    trackall unset verbose vi viraw xtrace
""".split())


def _option_runs(shell: str, name: str, setting: bool = True, long: bool = False) -> bool:
    """Does `shell` know option `name`, set by `-o name` or `--name` or unset by `+o name`, and still run a `-c` string?"""
    if shell == "zsh":
        name, names = name.lower().replace("_", ""), _ZSH_NAMES  # zsh ignores case and underscores, and in `--name` dashes
        name = name.replace("-", "") if long else name
    elif shell == "ksh":
        names = _KSH_NAMES
    else:
        return name in (_BASH_SET if shell == "bash" else _SHELL_SET)
    base = name if name in names else name[2:] if name.startswith("no") and name[2:] in names else ""
    on = setting == (base == name)
    return bool(base) and not (base == "exec" and not on) and not (base == "restricted" and on)


def _unsure_options(words: list[str], i: int) -> bool:
    """Does the shell at `words[i]` get an option before what it runs that may stop it running anything? That is an option
    outside those bash 3.2 and 5, zsh, dash and ksh were each found to run a `-c` string after (`sh` may be bash or dash,
    so it gets what both take), an option name some shell or version lacks, `-r`, which refuses a command with a slash,
    and `-t` before a script or a heredoc, where it runs only the first command, or in `sh`, which may be dash and refuse
    it, or ksh, which runs one line of a `-c` string."""
    shell = _base(words[i])
    letters = _SHELL_LETTERS.get(shell, _SHELL_LETTERS["sh"])
    first_only = False
    k = i + 1
    while k < len(words) and words[k] not in ("--", "-") and words[k][:1] in ("-", "+"):
        flag = words[k]
        if flag.startswith("--"):
            if flag not in _SHELL_LONGS.get(shell, ()) and not (shell in ("zsh", "ksh") and _option_runs(shell, flag[2:], long=True)):
                return True
            k += 1
            continue
        minus = flag[0] == "-"
        allowed = letters + ("cnost" if minus else "no")
        if len(flag) < 2 or any(letter not in allowed for letter in flag[1:]) or "o" in flag[1:-1]:
            return True
        if minus and "t" in flag:
            if shell in ("sh", "dash", "ksh"):  # dash refuses it, and ksh runs only the first line of a `-c` string
                return True
            first_only = True
        if minus and "c" in flag:
            return False
        if flag.endswith("o"):
            if k + 1 >= len(words) or not _option_runs(shell, words[k + 1], minus):
                return True
            k += 2
        else:
            k += 1
    return first_only


# The short options each shell takes and still runs a `-c` string after (`-n`, `-o`, `-s`, `-t` and `-c` are read apart,
# and `-r` is left out), and the long ones; `sh` gets what bash 3.2, bash 5 and dash all take.
_SHELL_LETTERS = {"bash": "abefhiklmpuvxBCEHPT", "zsh": "adefghiklmpuvwxyBCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
                  "dash": "abefilmuvxCEIV", "ksh": "abefhiklmpuvxBCEGH", "sh": "abefilmuvxCE"}
_SHELL_LONGS = {"bash": {"--login", "--noprofile", "--norc", "--posix", "--verbose", "--noediting", "--debugger", "--debug"},
                "zsh": {"--login", "--verbose", "--nologin", "--interactive", "--emacs", "--vi"},
                "ksh": {"--login", "--norc", "--verbose", "--nologin", "--interactive", "--emacs", "--vi"}}

def _takes_c(words: list[str], i: int) -> bool:
    """Does the shell at `words[i]` take `-c`, so it runs that string and never what a heredoc feeds it?"""
    k = i + 1
    while k < len(words) and words[k] != "--" and words[k][:1] in ("-", "+"):
        flag = words[k]
        if flag.startswith("-") and not flag.startswith("--") and "c" in flag:
            return True
        k += 2 if re.fullmatch(r"[-+]\w*[oO]", flag) else 1
    return False


def _given_script(words: list[str], i: int) -> bool:
    """Is the shell at `words[i]` given a script, so a heredoc it is fed is that script's input and never runs?"""
    value = "o" if _base(words[i]) == "zsh" else "oO"  # zsh's `-O` is an option of its own, not bash's shopt
    k = i + 1
    while k < len(words) and words[k] not in ("-", "--") and words[k][:1] in ("-", "+"):
        flag = words[k]
        if not flag.startswith("--") and "s" in flag:  # `-s` reads the commands from stdin
            return False
        k += 2 if flag[1:] and flag[-1] in value and not flag.startswith("--") or flag in ("--rcfile", "--init-file") else 1
    k += k < len(words) and words[k] == "--"
    # `2` is what a `2>err` leaves; `/dev/stdin` is the heredoc itself
    return k < len(words) and words[k] not in ("-", "/dev/stdin", "/dev/fd/0") and not words[k].isdigit()


_AFTER_GROUP = (["then"], ["do"], ["else"], ["elif"])  # keywords that may follow a group's `}` with no `;`


def _command_at(words: list[str], k: int = 0) -> int:
    """Where the command word is, from `k` on, past the words that leave the command the shell's own: `builtin`,
    `command -p`, `x=1`, `{`, `then`, zsh's `repeat 2`."""
    while k < len(words):
        word = words[k]
        if word in _LEADS or re.fullmatch(r"[A-Za-z_]\w*=.*", word) or word == "}" and words[k + 1:k + 2] in _AFTER_GROUP:
            k += 1
        elif word == "function" and words[k + 2:k + 3] == ["{"]:
            k += 2  # `function f { set -n; }` holds the command after the `{`
        elif word in ("-p", "--") and k and words[k - 1] in ("command", "builtin", "time"):
            k += 1
        elif word == "repeat":
            k += 2
        else:
            break
    return k


# Words before a command that leave it the shell's own: `builtin set -n` and `{ set -n; }` still stop the shell.
_LEADS = frozenset({"builtin", "command", "noglob", "nocorrect", "{", "(", "!", "if", "then", "else", "elif", "do",
                    "while", "until", "time"})


_NESTING = 3  # shells inside shells, as `bash -c "cmd /c ..."`, that are read
_PATH_LIMIT = 1024  # a script path longer than this is no path a project has
_RESOLVE_BUDGET = 20000  # path names one command may have resolved; past it the folder is unknown
_LOOKUP_COST = 100  # names one lookup of another user's home counts for: it asks the system, which is slower than a name
_ELSEWHERE = frozenset({"docker", "docker-compose", "podman", "kubectl"})  # a path in a container is not one here


_LINK_HOPS = 40  # links one resolve follows, as Linux does


def _real(path: str) -> str | None:
    """`os.path.realpath(path)`, or None past `_LINK_HOPS` links (on Windows the system's own limit), in a loop or once
    the hook run's time is up."""
    try:
        return _resolved(path)
    except (OSError, ValueError, RecursionError):
        return None


@functools.lru_cache(maxsize=1024)  # the same commands are read more than once in one hook run; a raise isn't kept
def _resolved(path: str) -> str:
    return _unprefixed(_windows_real(path)) if os.name == "nt" else _follow(path)


def _unprefixed(path: str) -> str:
    r"""`C:\x` and `\\server\share\x` for the `\\?\` and `\\?\UNC\` forms realpath can keep, so a project path compares equal."""
    if path.startswith("\\\\?\\UNC\\"):
        return "\\\\" + path[8:]
    return path[4:] if path.startswith("\\\\?\\") else path


_STRICT = {"strict": True} if sys.version_info >= (3, 10) else {}  # 3.9's realpath has no strict


def _windows_real(path: str) -> str:
    """ntpath.realpath of the deepest part of the path that exists, with the rest joined on. The system raises past its
    own count of links or in a loop, where ntpath.realpath would follow on by itself with no count."""
    path, tail = os.path.abspath(path), []
    while True:
        try:
            os.stat(path)
            return os.path.join(os.path.realpath(path, **_STRICT), *reversed(tail))
        except FileNotFoundError:
            parent, name = os.path.split(path)
            if not name:
                return os.path.join(path, *reversed(tail))
            if os.path.lexists(path):  # a link to nothing: where it leads is left unknown
                raise
            path, tail = parent, [*tail, name]


def _follow(path: str) -> str:
    """posixpath.realpath one link at a time, each charged to the hook run."""
    at, todo, hops = "/" if path.startswith("/") else os.getcwd(), path.split("/")[::-1], 0
    while todo:
        name = todo.pop()
        if not name or name == ".":
            continue
        if name == "..":
            at = posixpath.dirname(at)
            continue
        step = posixpath.join(at, name)
        try:
            link = stat.S_ISLNK(os.lstat(step).st_mode)
        except (OSError, ValueError):
            link = False
        if not link:
            at = step
            continue
        hops += 1
        if hops > _LINK_HOPS or not _charge(1):
            raise OSError(errno.ELOOP, "too many links to follow in time", step)
        target = os.readlink(step)
        at = "/" if target.startswith("/") else at
        todo += target.split("/")[::-1]
    return at


def _names(path: str) -> int:
    """How many names a resolve of this path looks at."""
    return path.count(os.sep) + (path.count(os.altsep) if os.altsep else 0) + 1


_POWERSHELL_ENV = _Lazy(r"\$(?:env:(\w+)|\{env:(\w+)\})", re.IGNORECASE)
_MOVES = {"cd", "pushd"}
_POWERSHELL_MOVES = _MOVES | {"set-location", "sl", "chdir", "push-location"}
# A command with none of these names, quotes and escapes dropped, has no move for `_moved_to` to read.
_MOVE_NAME = _Lazy("|".join(map(re.escape, sorted((*_POWERSHELL_MOVES, "pop-location", "popd")))))
_UNQUOTE = str.maketrans("", "", "'\"\\")


def _powershell_env(match: re.Match) -> str:
    """`$env:NAME` as the environment has it, with the name read without case. A name it lacks stays as written."""
    name = (match.group(1) or match.group(2)).lower()
    return next((value for key, value in os.environ.items() if key.lower() == name), match.group(0))


@functools.lru_cache(maxsize=8)
def _project_roots(project: str, env_project: str) -> tuple[str, tuple[str, ...]]:
    """The project folder resolved, and the folders a check script inside the project starts with. A hook run reads
    every call in the transcript against the same folder, so it resolves it once."""
    cwd = str(Path(project).resolve())
    return cwd, tuple(root.rstrip(os.sep) + os.sep for root in (cwd, str(Path(env_project or cwd).resolve())))


@_or_else(False)
def _project_check(hook_input: dict, command: str, powershell: bool = False) -> bool:
    """Whether this command is a check once a check script outside the project is set aside, since an agent that writes a
    script beside the project and runs it has graded its own work; one inside counts as the work's own test."""
    command = _without_here_strings(command) if powershell else command
    try:
        cwd, roots = _project_roots(str(cfg.project_dir(hook_input)), os.environ.get("CLAUDE_PROJECT_DIR") or "")
    except (OSError, RuntimeError, ValueError):
        return is_check(command, posix=not powershell)
    if re.search(r"[)`]/", command):  # a path that starts with a command's output can't be read here
        return is_check(command, posix=not powershell)
    # A `cd` inside a group or a command's output doesn't move what follows it. A quote, a comment or a heredoc body can
    # hide the real `(`, so any one anywhere turns the following off.
    subshell = bool(re.search(r"[()]" if powershell else r"[()`]", command))
    spent = 0

    def real(path: str, base: str | None) -> str | None:
        """Where a word of the command points, or None when this hook can't tell."""
        nonlocal spent
        try:
            if powershell:
                path = _POWERSHELL_ENV.sub(_powershell_env, path)
            if path.startswith("~") and path != "~" and not path.startswith("~/"):  # `~name` is looked up
                spent += _LOOKUP_COST
                if spent > _RESOLVE_BUDGET or not _charge(_LOOKUP_COST):
                    return ""
            path = os.path.expandvars(os.path.expanduser(path))
            path = path if powershell else _native(path)
        except ValueError:  # a NUL or a lone surrogate
            return None
        if len(path) > _PATH_LIMIT or re.search(r"[$\0]", path):
            return None
        if not (base or _rooted(path)):
            return None if base is None else ""  # "": a move was left unfollowed, so a relative path is somewhere else
        joined = os.path.join(base or "", path)
        cost = _names(joined)
        spent += cost
        # "": past a budget, or a resolve that stopped, the folder is unknown
        return "" if spent > _RESOLVE_BUDGET or not _charge(cost) else _real(joined) or ""

    def without_own(parts: list[list[str]]) -> list[list[str]]:
        base, kept = cwd, []
        for words in parts:
            elsewhere = any(_base(word) in _ELSEWHERE for word in words)
            kept.append(words if elsewhere else [
                word if not (_SCRIPT.fullmatch(word) or _BARE_SCRIPT.fullmatch(word)) or (at := real(word, base)) is None
                or any(os.path.normcase(at + os.sep).startswith(os.path.normcase(root)) for root in roots)
                else "true" for word in words])
            moves = _POWERSHELL_MOVES if powershell else _MOVES
            name = words[0].lower() if powershell else words[0]
            if name in moves and subshell:
                base = ""
            elif name in moves:  # a relative path after it starts there
                target = _move_target(words) if powershell else next((word for word in words[1:] if not word.startswith("-")), None)
                if target or not (powershell and name in ("push-location", "pushd")):  # a push with no path stays put
                    base = real(target, base) if target else None
        return kept
    return is_check(command, without_own, posix=not powershell)


_TOKEN = _Lazy(r"""(?P<word>(?:'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^\s;&|()<>'"\\])+)|(?P<redirect>\d*[<>]+&?)|(?P<op>[;&|()]+)""", re.S)


_BEFORE_COMMAND_WORDS = frozenset({"then", "do", "else", "elif", "if", "while", "until", "!", "{", "time"})


def _missing_word(command: str, names: list[str], start: int = 0, fold: bool = False, bases: set | None = None,
                  skip: set | None = None, first: bool = False) -> tuple[int, int] | None:
    """Where the first bare word of the command, from `start` on, that is one of `names` starts, and where the statement
    that holds it ends (the start of what an unconditional `;` or a line break lets run after it; a line break after `&&`,
    `||`, `|`, `|&`, `(` or `{` goes on, and so does a `then` or `do` with its body up to the `fi`, `done`, `else` or `elif`
    that closes it), or None when no such word stands there. A word with a quote in it and a redirect's target are not bare.
    `then`, `do`, `fi`, `done`, `else` and `elif` are keywords only where a command can start. `fold` reads names without
    case; `bases` is their base names, when the caller holds them; `skip` holds the starts of words that are not to count;
    `first` returns at the word, with the statement's end not read.
    Once the hook run's time is up, the whole command reads as one statement that holds the word."""
    after_redirect, spot, end, joins, bodies = False, None, None, False, 0
    previous, pos, fresh, seen = start, start, True, 0
    bases = bases or {os.path.basename(name).lower() if fold else os.path.basename(name) for name in names}
    while token := _TOKEN.search(command, pos):
        seen += 1
        if not seen % 2048 and not _charge(0):
            return start, len(command)
        pos, word, gap = token.end(), token["word"], command[previous:token.start()]
        here = fresh or "\n" in gap
        if bodies and here and word in ("fi", "done", "else", "elif"):
            bodies = 0 if word in ("else", "elif") and bodies == 1 else bodies - (word in ("fi", "done"))
            if not bodies:
                end = pos
                while end < len(command) and command[end] in " \t;":
                    end += 1
                break
            previous, fresh = pos, False
            continue
        opens = here and word in ("then", "do")
        if spot is not None and not bodies and not opens and ("\n" in gap and not joins or (
                token["op"] and ";" in token["op"] and "&" not in token["op"] and "|" not in token["op"]
                and not ((after := _TOKEN.search(command, pos)) and after["word"] in ("then", "do")))):
            end = previous + gap.index("\n") + 1 if "\n" in gap and not joins else pos
            break
        previous = pos
        bodies += spot is not None and opens
        if word == "\\\n":
            continue
        if word and word[0] == "#" and (token.start() == 0 or command[token.start() - 1] in " \t\n;&|("):
            pos = command.find("\n", pos) % (len(command) + 1)  # a comment runs to the line's end
            continue
        joins = word == "{" or bool(token["op"]) and token["op"].endswith(("&&", "||", "|", "|&", "("))
        fresh = bool(token["op"]) or here and word in _BEFORE_COMMAND_WORDS
        if token["redirect"]:
            after_redirect = True
        elif word:
            if (spot is None and not after_redirect and not _QUOTES.search(word)
                    and (os.path.basename(word).lower() if fold else os.path.basename(word)) in bases
                    and (skip is None or token.start() not in skip)):
                spot = token.start()
                if first:
                    return spot, pos
            after_redirect = False
        else:
            after_redirect = False
    return None if spot is None else (spot, len(command) if end is None else end)


_MISSING_STATEMENTS = 64  # the most parts a command is split into at its missing names; past it the command reads as no check
# Each option word is bounded, so a long run of letters backtracks a fixed number of steps. `eval` takes its string alone.
_SHELL_STRING = _Lazy(r"""\b((?:ba|z|da|k|)sh[ \t]+(?:(?:[-+][A-Za-z]{0,15}o[ \t]+\w[\w-]{0,23}|--[\w-]{1,24}|[-+]\w{1,16})[ \t]+){0,16}"""
                      r"""-[A-Za-z]{0,16}c[A-Za-z]{0,16}|eval(?:[ \t]+--)?)[ \t]+(?:'([^']*)'|"((?:\\.|[^"\\])*)")""")
_SHORT_OPTIONS = _Lazy(r"[-+][A-Za-z]+")


def _zsh_errexit(name: str) -> bool | None:
    """Whether a zsh option name is `errexit` (True), its negation (False) or another option (None); zsh reads names with no
    case, no underscores and no hyphens, and a `no` in front turns an option round."""
    name = name.lower().replace("_", "").replace("-", "")
    if name.startswith("no"):
        return False if name[2:] == "errexit" else None
    return True if name == "errexit" else None


def _stops_on_error(shell: str) -> bool:
    """Whether the options of a `sh -c` start (`-e`, `-eo pipefail`, `-o errexit`, the last one wins) leave it stopping at a
    failed command. For zsh that is also `-o err_exit`, `-o ERR_EXIT`, `--errexit` and the other spellings of its option."""
    stops, words = False, shell.split()
    zsh = bool(words) and os.path.basename(words[0]) == "zsh"
    words = words[1:]
    for n, word in enumerate(words):
        if zsh and word.startswith("--") and (named := _zsh_errexit(word[2:])) is not None:
            stops = named
        if not _SHORT_OPTIONS.fullmatch(word):
            continue
        for letter in word[1:]:
            if letter == "e":
                stops = word[0] == "-"
            elif letter == "o" and n + 1 < len(words):
                if (named := _zsh_errexit(words[n + 1]) if zsh else words[n + 1] == "errexit" or None) is not None:
                    stops = (word[0] == "-") == named
    return stops


def _inline_shell_strings(command: str, names: tuple | list = (), stops: bool = False, depth: int = 0, bases: set | None = None) -> str:
    """The command with each `sh -c 'line'` replaced by its line, down to `_NESTING` shells, so a word inside the string
    reads as a word of the command. A string a shell that stops on an error runs ends where the statement of the first of
    `names` ends: nothing after it ran."""
    if names and bases is None:
        names, bases = list(names), {os.path.basename(name) for name in names}

    def inline(match) -> str:
        if not _charge(0):
            return names[0] if names else match[0]  # past the hook run's time: a name left in place, so no check
        line = match[2] if match[2] is not None else re.sub(r'\\(["\\$`])', r"\1", match[3])
        here = stops if match[1].startswith("eval") else _stops_on_error(match[1])
        if stops and not here:
            return match[0]  # a shell of its own, which the next pass reads
        if here and names and depth < _NESTING:
            line = _inline_shell_strings(line, names, True, depth + 1, bases)
            if found := _missing_word(line, names, bases=bases):
                line = line[:found[1]]
        return line
    for _ in range(_NESTING):
        command, count = _SHELL_STRING.subn(inline, command)
        if not count:
            break
    return command


_CMD_MOVES = frozenset({"cd", "chdir", "pushd"})
_CMD_WORD = _Lazy(r"(?<![\w.-])cmd(?:\.exe)?(?![\w.-])", re.I)
_RUNNERS_AND_TASKS = _PACKAGE_MANAGERS | _TASK_FIRST | _TASK_ANY  # what ends on a command of its own that did not start
_CMD_STRING = _Lazy(r"""\bcmd(?:\.exe)?[ \t]+(?:/[A-Za-z][ \t]+){0,16}/[ckr][ \t]+(?:"((?:\\.|[^"\\])*)"|'([^']*)')""", re.I)


def _inline_cmd_strings(command: str) -> str:
    """The command with each `cmd /c "line"` replaced by its line, down to `_NESTING` shells, so a `cd` inside it reads as a word
    of the command."""
    def inline(match) -> str:
        return match[2] if match[2] is not None else re.sub(r'\\(["\\])', r"\1", match[1])
    for _ in range(_NESTING):
        command, count = _CMD_STRING.subn(inline, command)
        if not count:
            break
    return command


_ERREXIT_SHELL = _Lazy(r"(?<![\w$.-])((?:ba|z|da|k|)sh)((?:[ \t]+(?:[-+][A-Za-z]*o[ \t]+\w[\w-]{0,23}|--?[\w-]{1,24}|\+[A-Za-z]{1,16})){0,16})")


def _stopped_heredocs(command: str, names: list[str], bases: set | None = None) -> str:
    """The command with the body of each heredoc a shell that stops on an error reads cut where the statement of the first of
    `names` ends: nothing after it ran. A line with two heredocs or a tag that can't be read cuts to the command's end."""
    if "<<" not in command:
        return command
    lines, out, open_, i = command.split("\n"), [], [], 0
    while i < len(lines) and _charge(0):
        line = lines[i]
        i += 1
        out.append(line)
        opened = _heredocs(line, open_)
        if not opened:
            continue
        stops = any(_stops_on_error(m[1] + m[2]) for m in _ERREXIT_SHELL.finditer(line))
        dash, tag = opened[0][0], opened[0][1]
        end = len(lines)
        if len(opened) == 1 and tag != "\n":
            end = next((k for k in range(i, len(lines)) if (lines[k].lstrip("\t") if dash else lines[k]) == tag), len(lines))
        body = "\n".join(lines[i:end])
        if stops and (found := _missing_word(body, names, bases=bases)):
            body = body[:found[1]]
        out.extend(body.split("\n") if i < end or body else [])
        i = end
    return "\n".join(out + lines[i:])


_SILENCED = _Lazy(r"2>|&>|>&|\|&|(?<![\w$.-])exec(?![\w.-])")  # a failed move whose message may be hidden
_MOVE_OPTIONS = frozenset({"--", "-L", "-P", "-e", "-@", "-LP", "-PL"})
_LITERAL_TARGET = _Lazy(r"[\w./@%+,=-]+")


def _moves_to(command: str, at: int) -> str | None:
    """The folder a `cd` or `pushd` word that ends at `at` moves to, when it is one plain word, else None."""
    pos = at
    while token := _TOKEN.search(command, pos):
        word = token["word"]
        if not word or "\n" in command[pos:token.start()]:
            return None
        if word not in _MOVE_OPTIONS:
            return word if _LITERAL_TARGET.fullmatch(word) and word != "-" else None
        pos = token.end()
    return None


def _unfailed_moves(command: str, text: str) -> set[int] | None:
    """The starts of the `cd` and `pushd` words that did not fail, when each failed move line of the text names its folder
    and each folder is the plain target of one such word; None when that can't be told, so every one counts as failed."""
    targets = transcript.move_targets(text)
    if not targets or _SILENCED.search(command):
        return None
    spots, at = [], 0
    while len(spots) <= _MISSING_STATEMENTS and (found := _missing_word(command, ["cd", "pushd", "popd"], at, first=True)):
        word = _TOKEN.search(command, found[0])
        if not _charge(0) or not word or (target := _moves_to(command, word.end())) is None:
            return None
        spots.append((found[0], target))
        at = word.end()
    if not spots or len(spots) > _MISSING_STATEMENTS:
        return None
    failed = set()
    for target in set(targets):
        hits = [spot for spot, folder in spots if folder == target]
        if len(hits) != 1:
            return None
        failed.add(hits[0])
    return {spot for spot, _ in spots} - failed


_STATUS = _Lazy(r"\$\??\?|\$\{\?\}|\$\{?(?:LASTEXITCODE|PIPESTATUS|(?-i:status))\b", re.I)  # zsh's `$status` is `$?`
_SAYS_STATUS = frozenset({"echo", "printf", "print", "write-host", "write-output", "write-error", "exit", "return"})
_STATEMENT_START = _Lazy(r"[;&|\n({`]")
_STATEMENT_END = _Lazy(r"\|\||&&|\|&?|[;&\n)}]")


_WORD_HEAD = _Lazy(r"\S{1,14}")  # no word of `_SAYS_STATUS` or `_BEFORE_COMMAND_WORDS` is longer


def _before_status(part: str) -> str:
    """What of the statements that follow a missing name runs whatever it did: the part up to the first statement that uses the
    status of what ran before it in a test (`[ $? -eq 0 ] && pytest`, `if ($?) { pytest }`), whose check ran only if that did.
    An `echo` of the status tests nothing, unless it pipes the number on."""
    begin, scanned, piped, first, end = 0, 0, True, None, None
    for n, found in enumerate(_STATUS.finditer(part)):
        if not n % 2048 and not _charge(0):
            return ""
        for stop in _STATEMENT_START.finditer(part, scanned, found.start()):
            begin, first = stop.end(), None
        scanned = found.end()
        if first is None:
            first, at = "", begin
            while head := _WORD_HEAD.search(part, at):
                at = head.end()
                if head[0] not in _BEFORE_COMMAND_WORDS:
                    first = head[0].lower()
                    break
        if first in _SAYS_STATUS:
            if piped and not (end and end.start() >= found.end()):
                end = _STATEMENT_END.search(part, found.end())
                piped = end is not None  # past the last end, no later status has one either
            if not piped or end[0] not in ("|", "|&"):
                continue
        return part[:begin]
    return part


_ASSIGNMENT = _Lazy(r"[A-Za-z_]\w*=\S*")
_BREAK = _Lazy(r"&&|\|\||;|\n")
_NOT_PLAIN = _Lazy(r"""[|&()$`#'"<>\\]""")  # a pipe, background, group, substitution, comment, quote, redirect or backslash hides what ran first


def _first_statement_is_check(hook_input: dict, command: str, powershell: bool) -> bool:
    """Whether a check ran when a command that did not start is no word of the command: only the command's first statement
    counts, when it is a plain check. Anything later may have been skipped by `&&` or `if`, and a pipe, a substitution, a quote
    or a comment can hide what the first statement did. A wrapper or a runner may be the command that did not start."""
    command = command.lstrip()
    end = _BREAK.search(command)
    first = command if end is None else command[:end.start()]
    if not _charge(0) or _NOT_PLAIN.search(first):
        return False
    words = [word for word in _WORDS.findall(first) if not _ASSIGNMENT.fullmatch(word)]
    if (not words or not _RUNNERS_AND_TASKS.isdisjoint(_base(word) for word in words)
            or _base(words[0]) in _OWN_FLAGS or any(" ".join(words[:n]) in _WRAPPERS for n in (1, 2, 3))):
        return False
    return _project_check(hook_input, first, powershell)


_MAKE_STATEMENT = _Lazy(r"(?<![\w.-])g?make(?![\w.=-])(?:\$\([^()\n]*\)|[^;&|\n()])*")


def _without_goals(command: str, goals: list[str]) -> str:
    """The command with these goals taken out of its `make` statements."""
    goal = re.compile(r"(?<![^\s'\"])(?:" + "|".join(map(re.escape, set(goals))) + r")(?![^\s'\"])")
    return _MAKE_STATEMENT.sub(lambda found: goal.sub("", found[0]), command)


def _check_started_in(hook_input: dict, tail: str, since: float, read: dict | None = None, slack: float = _SAME_MESSAGE_SLACK) -> float:
    """When the last check command that ran after `since` started, in a transcript's tail. 0 for none. One that started up to
    `slack` seconds before counts too, unless its result came before the edit made at `since`. `read` holds what this hook
    run already read, by call."""
    # Newest first: once the hook run's budget is spent, the commands left unread are the oldest, and count as no check.
    rows = []
    for stamp, block in _stamped(tail, '"command"'):
        command = block["input"].get("command") if isinstance(block.get("input"), dict) else None
        if isinstance(command, str) and command.strip():
            rows.append((stamp, block, command, block["id"] if isinstance(block.get("id"), str) else None))
    last = {call: i for i, (*_, call) in enumerate(rows)}  # a repeated id is read from its newest row only, whatever its stamp
    found = [row for i, row in enumerate(rows) if row[0] >= since - slack and (row[3] is None or last[row[3]] == i)]
    early = {call for stamp, *_, call in found if call and stamp < since}
    if early and (over := transcript.rows(tail).before_edit(early, since, slack)):
        found = [row for row in found if row[3] not in over]
    commands = {call: (command, block.get("name") == "PowerShell") for _, block, command, call in found if call}

    def ran(call: str, names: list[str], text: str = "") -> bool:
        """Whether a check ran apart from the names its shell could not find: one that is no bare word of the command is
        something its own script ran, unless the runner ended on it; else a check must stand before the first of them, or
        after the `;` or line break that ends the statement of one."""
        if call not in commands or not _charge(0):
            return False
        command, powershell = commands[call]
        idle, never = transcript.idle_goals(text), transcript.tool_lines(text)
        given = command = _without_goals(command, idle) if idle else command
        ended = transcript.runner_ended(text)
        if not ended and transcript.only_headers(text):  # a pipe hides the 127
            names = [*names, *sorted(_PACKAGE_MANAGERS)]
        if ended and (not names or transcript.cut(text)):
            return False  # no name read, or one that may be hidden: the check itself may be the command that did not start
        moved = transcript.CD in names
        if moved:  # a failed `cd` is found by its own word, whatever its target
            names = [name for name in names if name != transcript.CD] + sorted(_POWERSHELL_MOVES | {"pop-location", "popd"} if powershell else _MOVES | {"popd"})
        if transcript.CMD_PATH in names:  # cmd's path error says a `cd` failed only where a `cmd` line has one
            names = [name for name in names if name != transcript.CMD_PATH]
            if _CMD_WORD.search(command):
                names += sorted(_CMD_MOVES)
                command = _inline_cmd_strings(command)
        command = command if powershell else _stopped_heredocs(_inline_shell_strings(command, names), names)
        if not _charge(0):
            return False
        skip = _unfailed_moves(command, text) if moved and not powershell else None
        found = _missing_word(command, names, fold=powershell, skip=skip)
        if found is None:
            if ended or never:
                return _first_statement_is_check(hook_input, command, powershell)
            return not idle or _project_check(hook_input, given, powershell)
        parts, at = [], 0
        while found and len(parts) <= _MISSING_STATEMENTS and _charge(0):
            parts.append(command[at:found[0]].rstrip(" \t\n;&|"))
            at = found[1]
            found = _missing_word(command, names, at, powershell, skip=skip)
        parts.append(command[at:])
        parts[1:] = [_before_status(part) for part in parts[1:]]
        return len(parts) <= _MISSING_STATEMENTS and bool(
            _charge(0) and any(part.strip() and _project_check(hook_input, part, powershell) for part in parts))
    refused = transcript.rows(tail).refused({call for *_, call in found}, ran, _charge)  # one scan of the tail for every command
    read = dict(read or {})
    for stamp, block, command, call in reversed(found):
        if call in read:
            if read[call] and call not in refused:
                return stamp
            continue
        if not _charge(0):
            break
        if call not in refused and _project_check(hook_input, command, block.get("name") == "PowerShell"):
            return stamp
    return 0.0


def unverified_edit(hook_input: dict) -> str | None:
    session_id = hook_input.get("session_id")
    record = edit_record.load(session_id)
    if not record.unchecked():
        return None
    tail = session.transcript_tail(hook_input.get("transcript_path"), _TAIL)
    if tail is None:
        return None  # no transcript, as under --no-session-persistence, so no telling whether a check ran
    ran = _check_started_in(hook_input, tail, record.edited_at)
    edit_record.note_checked_or_asked(session_id)  # either a check ran, or we ask once for this batch of edits
    if ran:
        return None
    checks = ("for code, the project's tests, type check or linter, and "
              f"{cfg.PLUGIN_NAME}:verifier for a check that takes more than one command; for figures or a spreadsheet, a "
              "recompute or a diff against known values")
    return (
        "Model Router: an agent changed project files and nothing has checked them yet, so its report is the only "
        f"word on them. The work's own check comes next: {checks}. Work with no check to run (a document, an "
        f"analysis, code that no test covers) gets a review instead: {cfg.PLUGIN_NAME}:reviewer, briefed with the "
        "request and the files, reads the work itself against its sources, and what it finds wrong goes back to "
        "the writer as a redo. A compare against the agent's report leaves the files themselves unread, and this "
        "conversation wrote the brief, so the review goes to an agent that didn't. Work that isn't finished or "
        "that waits on the user ends the turn with one line saying so."
    )


_EARLY = ("Model Router: no check has run on what the agent changed. Once the work is all in, and before the reply that "
          "ends the turn, run the tests, type check or linter that cover it, or where none does, start "
          f"{cfg.PLUGIN_NAME}:reviewer on it. Reading it over yourself counts as neither.")


def unchecked_at_return(session_id: str | None) -> str | None:
    """What to say when an agent's work comes back with no check run on what agents changed; not while a background agent
    still runs, and once per batch of edits (the Stop check still asks at the turn's end)."""
    record = edit_record.load(session_id)
    if not record.agent_work_unwarned():
        return None
    if calls.launching(session_id):
        return None
    return _EARLY if edit_record.note_early_line(session_id, record.edited_at) else None


_WATCHERS = ("shell", "monitor")


def still_running(hook_input: dict) -> bool:
    """Background work that can still change the project (hooks.md#stop-input) means the turn is paused, not done. A
    shell or a monitor only runs or watches; every other kind counts, an unknown one too."""
    tasks = hook_input.get("background_tasks")
    return isinstance(tasks, list) and any(isinstance(task, dict) and task.get("type") not in _WATCHERS for task in tasks)


@_one_run
def before_stop(hook_input: dict, settings: Settings) -> str | None:
    if hook_input.get("stop_hook_active") or settings.mode != "auto" or not settings.verify_gate \
            or still_running(hook_input):
        return None
    return unverified_edit(hook_input)


for _name, _value in list(globals().items()):
    if type(_value) is _Lazy:
        _value.name = _name
        if _value.real is not None:
            globals()[_name] = _value.real
del _name, _value
