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

# A script named for a check: test_api.py, run_checks.sh, run_checks.ps1, lint.sh, verify.sh. `checkout.sh`, `verify-token.js` and
# `lint_fix.py` are not.
_SCRIPT = re.compile(r"(?:\S*/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?"
                     r"|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate)\.(?:py|[cm]?js|ts|rb|sh|ps1|cmd|bat)")
# A task named for setting up, cleaning, fixing or watching checks nothing: `lint:fix`, `test-setup`, `test:watch`.
# `format` alone is one of those, but a task that starts with `check` and names it, `check-format`, runs `prettier --check`.
_TASK = re.compile(r"(?![\w:.-]*[:_-](?:fix|data|setup|clean|seed|env|db|reset|fixtures|install|server|watch|updates|gen"
                   r"|bundle|autofix|fixall|write|staged)(?![^\W_]))"
                   r"(?!(?!check[:_-])[\w:.-]*[:_-]format(?![^\W_]))"
                   r"(?:tests?|lint|type-?check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer"
                   r"|detekt)(?:[:_-][\w:.-]*)?")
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
    "just": {"-f", "--justfile", "-d", "--working-directory"},
    "cargo": {"-C", "--config", "-Z", "--color", "--manifest-path"},
    "go": {"-C"},
    "task": {"-d", "--dir", "-t", "--taskfile", "-o", "--output", "-C", "--concurrency", "-I", "--interval", "--sort"},
    "mage": {"-d", "-w", "-t", "-compile", "-gocmd", "-goos", "-goarch", "-ldflags"},
    "composer": {"-d", "--working-dir"},
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},  # `stdbuf -o0 FOO=1 pytest` runs `FOO=1`
    "xargs": {"-a", "-d", "-E", "-I", "-L", "-n", "-P", "-s", "-J", "-R", "-S", "--arg-file", "--delimiter", "--max-args",
              "--max-procs", "--max-chars", "--max-lines", "--process-slot-var"},
    "time": {"-o", "-f", "--format", "--output"},  # `/usr/bin/time -p true` runs `true`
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
_WRAPPERS = {**dict.fromkeys(("sudo", "env", "time", "coproc", "nice", "nohup", "stdbuf", "xargs", "npx", "pnpx", "bunx",
                              "uvx", "nyc", "c8", "if", "then", "else", "elif", "do", "while", "until", "!", "{",
                              "command", "exec", "eval", "watch", "xvfb-run", "cross-env", "caffeinate", "unbuffer",
                              "chronic", "ionice", "arch", "elixir -S", "devbox run",
                              "uv run", "uv tool run", "pipx run", "poetry run", "pipenv run", "pdm run", "hatch run",
                              "rye run", "conda run", "mamba run", "pixi run", "bundle exec", "rbenv exec",
                              "asdf exec"), 0),
             "function": 1,
             **dict.fromkeys(("timeout", "gtimeout", "rvm", "nvm exec", "mise exec", "mise x", "docker exec", "docker run",
                              "docker compose run", "docker compose exec", "docker-compose run", "docker-compose exec",
                              "podman exec", "podman run", "kubectl exec", "direnv exec", "nix develop", "nix shell",
                              "flock", "script"), 1),
             **dict.fromkeys(("command -v", "command -V"), None)}  # these only say where a command is
# Wrappers that read `x=1` before the command as an assignment; the others run a command named `x=1`, which fails.
# The shell's own words take `a[1]=1` too, where zsh reads it after `env` as a pattern that matches no file.
_TAKE_ASSIGNS = frozenset({"sudo", "env", "cross-env", "watch"})
_SHELL_ASSIGNS = frozenset({"time", "eval", "if", "then", "else", "elif", "do", "while", "until", "!", "{", "function"})
# The flag whose value is a whole command line, read as `sh -c` reads one.
_LINE_FLAGS = {"nix-shell": ("--run", "--command"), "env": ("-S", "--split-string")}
_COMMANDS = (_RUNNERS | set(_SUBCOMMAND) | _TASK_FIRST | _TASK_ANY | _PACKAGE_MANAGERS | _SHELLS | set(_INLINE)
             | set(_WINDOWS_SHELLS)
             | set(_LINE_FLAGS) | {key.split()[0] for key in (*_WRAPPERS, *_FORMATTERS)} | {"coverage", "composer"})
_PYTHON = re.compile(r"py(?:thon[\d.]*)?")  # `py` is the Windows launcher
_VARIABLE = re.compile(r"\$\{?\w+\}?")  # "$PY -m pytest": a variable that holds the interpreter
_ASSIGN = re.compile(r"[A-Za-z_]\w*(?:\[[1-9]\d*\])?\+?=")  # zsh fails on `a[0]=1 cmd` and `a[x]=1 cmd`
_EVAL_ASSIGN = re.compile(r"[A-Za-z_]\w*\+?=")  # zsh gives `eval` the word `a[1]=1` as a pattern that matches no file
_PLAIN_ASSIGN = re.compile(r"[^\s=\[\]*?]+=")  # `env` sets any `name=value`; zsh fails on a pattern that matches no file
_ARRAY_NAME = re.compile(r"[A-Za-z_]\w*(?:\[[^\]]*\])?\+?=")
_HEREDOC = re.compile(r"""(?<!<)<<(?!<)(-?)[ \t]*((?:[^\s'"\\<>|&;()]|\\.|'[^']*'|"(?:[^"\\]|\\.)*")+)""")
_TAG_QUOTE = re.compile(r"""'([^']*)'|"((?:[^"\\]|\\.)*)"|\\(.)""")  # a heredoc tag's quotes and backslashes, which bash drops
# A pipe with no command after it, or a `<` with a pipe for its file, is a syntax error, so nothing in the command runs.
# The look back comes after the `|` or `<`, so a search skips straight to one.
_EMPTY_PIPE = re.compile(r"\|(?<![\\|]\|)(?:&|(?![&|]))\s*(?:[|&;)]|!(?!\S)|$)|<(?<![<\\]<)\s*\|")
_BASH_ESCAPE = re.compile(r"\\([\\$`\n])|\$[({]|`")  # what bash rewrites in an unquoted heredoc's body
_SEPARATORS = frozenset(";&|()`\n")
_FD_DUP = re.compile(r"(?<![^\s;&|()])(\d*)([<>])&(?:\d+|-)(?![^\s;&|()<>])")  # `2>&1`, `>&2`, `<&3`, `3>&-`
_FD_FILE = re.compile(r"""(?<![^\s;&|()])(?:&(?=>)|(?:[02-9]|\d\d+)>>?[ \t]*(?:"[^"\n]*"|'[^'\n]*'|[^\s'"<>|&;()]+))""")
_PLAIN = re.compile(r"(?:[^\\'\"`$(#]|\$(?!\()|(?<=[^ \t\n;&|()])#)+")
_PLAIN_GROUPED = re.compile(r"(?:[^\\'\"`$()#]|\$(?!\()|(?<=[^ \t\n;&|()])#)+")  # inside `(` or `$(`, where `)` closes
_PLAIN_QUOTED = re.compile(r"[^\\\"$`]+")  # inside double quotes
# An input redirect, with the descriptor it names when a number or a `{name}` stands alone before it; `{fd}<&-` fails
# with no `$fd`, so it reads as one of 0. `<<<`, `<<` and `<>` go with their descriptor.
_INPUT_REDIRECT = re.compile(r"(?:(?<!\S)(\d+|\{[A-Za-z_]\w*\}(?!<&-)))?<(?:<<?|>)?(?!\()")
# What may follow cat's heredoc: its `-`, the end of a `( ... )` or `{ ...; }` it is alone in, a pipe or `|&`, then `tee`s.
_CAT_PIPE = re.compile(r"[ \t]*(?:-[ \t]*)?(?:(\)|;[ \t]*[)}])[ \t]*)?\|(?:&|(?!\|))"
                       r"((?:[ \t]*tee(?:[ \t]+[^\s;&|<>()`$'\"\\]+)*[ \t]*\|(?:&|(?!\|)))*)")
# `f()` or `function f`: a function definition, whose body runs only when called.
_DEFINES = re.compile(r"(?:^|[\s;&|(){}])[^\s;&|()<>=$`{}]+[ \t]*\([ \t]*\)|(?:^|[;&|(){}])[ \t]*function[ \t]+[^\s;&|()<>]")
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
_DETACHED = re.compile(r"(?<![&>|<\\])&(?=\s|\)|$)")
# In PowerShell an `&` that opens a statement runs the command after it, and only one after a command is a job.
# So is a `Start-Job` or a `Start-Process` with no `-Wait`, as a statement or as what a variable is set to.
_DETACHED_POWERSHELL = re.compile(r"[^\s;|({=&><][ \t]*&(?=\s|\)|$)"
                                  r"|(?:^|[;|({&=])[ \t]*(?:start-job|sajb|start-threadjob"
                                  # Only an `Invoke-Command` with `-AsJob` is a job; `_without_idle_invoke_command` blanks the rest.
                                  r"|invoke-command|icm"
                                  # A bare `start` with no command after it is a hashtable key or a switch label.
                                  r"|(?:start-process|saps|start(?=[ \t]+[^\s={]))"
                                  # A `-Wait` more than 300 away reads as no wait: a job too many, never one too few.
                                  r"(?!(?:[^;|&\n`]|`[ \t]*\n|`){0,300}\s-wait\b(?!:[ \t]*\$false)))(?![\w-])",
                                  re.IGNORECASE | re.MULTILINE)
# A statement runs to a `;`, `|`, `&` or line break, and a backtick before a line break joins the next line.
_ASJOB = re.compile(r"\s-asjob\b(?!:[ \t]*\$false)", re.IGNORECASE)
_STATEMENT_RUN = re.compile(r"(?:[^;|&\n`]|`[ \t]*\n|`)+")
_INVOKE_COMMAND = re.compile(r"((?:^|[;|({&=])[ \t]*)(invoke-command|icm)(?![\w-])", re.IGNORECASE | re.MULTILINE)
# A command that ends a job it started: `kill %1`, `kill $PID`, `wait $PID`. A `wait` alone ends them all.
_REAPS = re.compile(r"(?<![^;&|({\n])[ \t]*(?:(?:then|do|else)[ \t]+)?(wait|p?kill)(?![\w.-])[ \t]*([^;&|)\n]*)")
# `$p.WaitForExit()` waits for the process `$p` holds; with a timeout it may return with the process still running.
_REAPS_POWERSHELL = re.compile(r"(?:(?<![^;&|({=\n])[ \t]*|(?<=[\w)\]])\.(?=waitforexit\(\s*\)))"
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
    heredoc, calls, read, background, commands = 0.0, {}, {}, set(), []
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
    for stamp, call, block, given, command in commands:
        if not read.get(call) and (given.get("run_in_background") is True
                                   or _detaches(command, block.get("name") == "PowerShell")):
            background.add(call)
        if _heredoc_writes(hook_input, command, block.get("name") == "PowerShell"):
            heredoc = max(heredoc, stamp)
    started, now, finished = _started(transcript_path), store.now(), transcript.rows(tail).notified(background)
    ran = {call: (start, finished.get(call) or (now if call in background else end))
           for call, (start, end) in zip(calls, _ran_until(tail, calls))}
    background -= set(finished)
    # An agent can meet two or three hooks: a hand-back, a stop, a stop again after a message. One scan covers its
    # shell calls until it runs another, unless one runs in the background and can still change a file.
    agent, latest = hook_input.get("agent_id"), round(max(calls.values(), default=0.0), 3)
    found = None if background else edit_record.load(hook_input.get("session_id")).scan_found(agent, latest)
    scan = bool(calls and started and found is None)
    checks = [call for call in calls if read.get(call)]
    return _Shell(tail, ran, checks, heredoc, _changed_on_disk(hook_input, started) if scan else [], whole, started,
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
    return 0.0 if not wrote or _check_started_in(hook_input, shell.tail or "", wrote + _SAME_MESSAGE_SLACK, shell.read) else wrote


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


_SAFE_NAME = re.compile(r"[\w./@+()\[\]-]{1,160}", re.ASCII)
_AGENT_NAME = re.compile(r"[\w-]{1,80}", re.ASCII)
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
_REDIRECT = re.compile(r"""(?:(?<![<>&\d])|(?<![\w<>&])1|(?<![<>&])&)>>?(?:\||&(?![\d-]))?[ \t]*(?:"([^"\n]+)"|'([^'\n]+)'|([^\s'"<>|&;()]+))""")
# A PowerShell here-string opens on a line ending in `@'` or `@"` and closes on a line starting with `'@` or `"@`.
_HERE_STRING_OPEN = re.compile(r"""(?:^|[ \t=(,])@(['"])[ \t]*$""")
# `tee` is Tee-Object's alias, so it counts only as the first word of a statement.
_POWERSHELL_WRITER = re.compile(r"(?:\b(?:set-content|add-content|out-file|tee-object)\b|^\s*tee(?![\w-]))(.*)", re.IGNORECASE)
_POWERSHELL_PATH_FLAGS = {"-path", "-filepath", "-literalpath"}
_POWERSHELL_SWITCHES = {"-nonewline", "-force", "-append", "-passthru", "-noclobber", "-confirm", "-whatif",
                        "-asbytestream", "-usetransaction", "-verbose", "-debug"}
# Quoted text is matched first, so a `>` inside it is not read as a redirect.
_QUOTED_OR_REDIRECT = re.compile(r"""'[^']*'|"(?:`.|[^"`])*"|""" + _REDIRECT.pattern)
# The writer's own statement: up to the first `;`, `|` or `&` outside quotes.
_STATEMENT = re.compile(r"""(?:'[^']*'|"[^"]*"|[^;|&'"])*""")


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
    the folder each push left, for a pop to go back to."""
    for words in _parts(line):
        name = words[0].lower()
        if name in ("pop-location", "popd"):
            base = pushed.pop() if pushed else None
        elif name in _POWERSHELL_MOVES:
            if name in ("push-location", "pushd"):
                pushed.append(base)
            target = _move_target(words)
            if re.search(r"[$`]", target or ""):  # a variable or a command's output may be the project
                base = None
            elif target or name not in ("push-location", "pushd"):  # a push with no path stays where it is
                base = os.path.join(base, target) if base and target else target
    return base


# A word that is `cd` or `tee` once its quotes and escapes are gone.
_CD_OR_TEE = re.compile(r"""c["'\\]*d|t["'\\]*e["'\\]*e""")


@_or_else(True)
def _heredoc_writes(hook_input: dict, command: object, powershell: bool = False) -> bool:
    """Does this shell command write a project file through a heredoc, as `cat > notes.md <<EOF` does, or, in
    PowerShell, from a here-string?"""
    if not isinstance(command, str) or not powershell and "<<" not in command:
        return False
    # A lone `<<` has no heredoc before it to hide its line.
    lines = command.splitlines() if powershell else (_without_heredocs(command) if command.count("<<") > 1 else command).split("\n")
    readable = _outside_here_strings(lines) if powershell else set()
    moves = powershell and _MOVE_NAME.search(command.translate(_UNQUOTE).lower())  # no move word, no move to track
    base, pushed, spent = None, [], 0

    def reaches(path: str) -> bool:
        """`_in_project`, until the command has had more names resolved than the budget allows: then a write."""
        nonlocal spent
        if len(path) > _PATH_LIMIT:  # too long to resolve: counted, as a move this long is not followed
            return True
        cost = _names(path) + 3 * _names(str(cfg.project_dir(hook_input)))  # `_in_project` also resolves the cwd and both roots
        spent += cost
        return spent > _RESOLVE_BUDGET or not _charge(cost) or _in_project(hook_input, path)

    for n, line in enumerate(lines):
        if n in readable:
            if n and n - 1 not in readable:  # a closing `"@` would pair with a quote after it
                line = line.lstrip()[2:]
            targets = []
            for statement in filter(None, _STATEMENT.findall(line)):  # a move counts only for what comes after it
                targets += [os.path.join(base, path) if base else path for path in _here_string_targets(statement)]
                base = _moved_to(statement, base, pushed) if moves else base
        elif _HEREDOC.search(line):
            # A `cd` on this line moves a relative target, unless the line holds a subshell or a quoted `~`, or the folder is unknown.
            here, quoted_tilde = "", "~" in line and re.search(r"""["'\\]~|~["'\\]""", line)
            parts = _parts(line) if _CD_OR_TEE.search(line) else []
            subshell = parts and (quoted_tilde or re.search(r"[()`]", line) and re.search(r"[()`]", _bare(line)))
            for words in [] if subshell else parts:
                if words[0] == "cd":
                    target = words[1] if len(words) > 1 else "$"
                    try:
                        here = "" if re.search(r"[$`]|^-", target) else os.path.join(here, _native(_own_home(target)))
                    except ValueError:  # a NUL or a lone surrogate in the home folder's path
                        here = ""
            files = [next(filter(None, found)) for found in _REDIRECT.findall(line)] if ">" in line else []
            files += [word for words in parts if words[0] == "tee" for word in words[1:] if not word.startswith("-")]
            if quoted_tilde and any(path.startswith("~") for path in files):  # bash leaves that `~` alone, so it can't be read as the home
                return True
            targets = [os.path.join(here, _native(path)) for path in files]
        else:
            continue
        # A target with a variable or a command in it could be anywhere.
        if any(not path.startswith("/dev/") and not re.search(r"[$`]", path) and reaches(path) for path in targets):
            return True
    return False


def _ran_until(tail: str | None, started: dict) -> list[tuple[float, float]]:
    """When each of these tool calls started and ended; one with no result in the transcript yet ended when the next call
    started, or is still running."""
    later = sorted(stamp for stamp, _ in _stamped(tail, '"tool_use"'))
    ended = transcript.rows(tail).ended(started)
    return [(start, ended.get(call) or next((stamp for stamp in later if stamp > start), store.now()))
            for call, start in started.items()]


_STAMP = re.compile(r'"timestamp"\s*:\s*"([^"]+)"')


def _started(transcript_path: object) -> float:
    """When a transcript begins, or 0 when it can't be read."""
    try:
        with open(os.path.expanduser(str(transcript_path or "")), "rb") as fh:
            found = _STAMP.search(fh.read(256 * 1024).decode("utf-8", "replace"))
        return transcript.time_of(found.group(1)) if found else 0.0
    except (OSError, ValueError):
        return 0.0


# Folders that hold dependencies, caches and build output, not an agent's work.
_NOT_WORK = frozenset({"node_modules", "__pycache__", "venv", "target", "dist", "build", "vendor"})
_FOLDS = os.name == "nt" or sys.platform == "darwin"  # git's guess on a volume with no repository config to read
_SECTION = re.compile(r"\s*\[([^\]]*)\](.*)")
_HEADER = re.compile(r'[-.A-Za-z0-9]+(?: "(?:[^"\\]|\\.)*")?')  # git's `name` or `name "subsection"`, nothing else
_KEY = re.compile(r"\s*(?:[#;].*|[A-Za-z][-A-Za-z0-9]*(?:\s*[=#;].*)?\s*)?")  # a key git reads, with its value or comment
# A `#` or `;` starts a comment outside double quotes only. A quote left open runs to the end of the line.
_IGNORECASE = re.compile(r'\s*ignorecase\s*(?:=\s*((?:[^#;"\\]|\\.|"(?:[^"\\]|\\.)*(?:"|$))*?))?\s*(?:[#;].*)?$', re.IGNORECASE)
_CONTINUED = re.compile(r'(?:[^#;"\\]|\\.|"(?:[^"\\]|\\.)*")*\\')  # a value that goes on past its trailing backslash
_BOOLEANS = {**dict.fromkeys(("true", "yes", "on"), True), **dict.fromkeys(("false", "no", "off", ""), False)}
# Any other value git reads as C's strtoimax does in base 0, with a k, m or g unit, and refuses outside a 32-bit int.
_INTEGER = re.compile(r"([+-]?)(0[xX][0-9a-fA-F]+|0[0-7]*|[1-9][0-9]*)([kKmMgG]?)")
# The scan stops at whichever comes first, so a slow disk or a long .gitignore can't run the hook into its timeout.
_SCAN_LIMIT, _SCAN_SECONDS = 20000, 3.0


def _changed_on_disk(hook_input: dict, since: float) -> list[tuple[float, str, int]]:
    """The time, path and size of each project file changed after `since`, less what .gitignore leaves out; a project
    past the scan limit reads as what the scan reached, and a home folder or drive root is never scanned."""
    # A file dated in the future would read as changed at every stop.
    found, now = [], store.now()
    try:
        home = Path.home()
        project, cwd = (root if root != Path(root.anchor) and not os.path.samefile(root, home) else None for root in (
            Path(os.environ.get("CLAUDE_PROJECT_DIR") or cfg.project_dir(hook_input)).resolve(), cfg.project_dir(hook_input).resolve()))
    except (OSError, RuntimeError):
        return found
    # A cwd inside the project is scanned with it, unless a dot folder the scan skips holds it, as one does an
    # agent's worktree. A cwd above the project would bring in the folders beside it.
    apart = project and cwd and cwd != project and cwd not in project.parents and (
        project not in cwd.parents or any(part.startswith(".") for part in cwd.relative_to(project).parts))
    roots = [root for root in (project, cwd if apart or not project else None) if root]
    for root in roots:
        found += _scan(root, since, now)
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


def _scan(root: Path, since: float, now: float) -> list[tuple[float, str, int]]:
    stop_at = time.monotonic() + _SCAN_SECONDS
    folds = _folds(root)
    found, seen, todo = [], 0, [(str(root), 0, [])]
    while todo:
        folder, depth, rules = todo.pop()
        # Rules a folder's own .gitignore holds come after its parents', so they win.
        rules = rules + own if (own := _ignore_rules(Path(folder), depth, folds)) else rules
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    seen += 1
                    if seen > _SCAN_LIMIT or time.monotonic() > stop_at:
                        return found
                    if entry.name.startswith("."):
                        continue
                    parts = entry.path[len(str(root)) + 1:].replace(os.sep, "/").split("/")
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            name = entry.name.lower() if folds else entry.name
                            if name not in _NOT_WORK and not _ignored(parts, rules, True) and not _junction(entry):
                                todo.append((entry.path, len(parts), rules))
                            continue
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if since < info.st_mtime <= now and not _ignored(parts, rules, False):
                        found.append((info.st_mtime, entry.path, info.st_size))
        except OSError:
            continue
    return found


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


def _ignore_rules(folder: Path, depth: int, folds: bool) -> list[_Rule]:
    """A folder's .gitignore, each name matched alone as fnmatch reads it, so no pattern can make a match run long."""
    # shortcut: no backslash escapes. Read them once a project's ignored output still shows up.
    path = folder / ".gitignore"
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


_ARITHMETIC = re.compile(r"(\$|(?:^|[;&|(`{\n])[ \t]*)(\(\((?:[^()$`]|\$(?!\()|\([^()$`]*\))*\)\))")
_ARITH_TOKEN = re.compile(r"\s*(?:(\d[\w.#@]*)|([A-Za-z_]\w*)|(\$(?:[A-Za-z_]\w*|\{[^{}$]*\}|[0-9?#!@*$-]))"
                          r"|(\*\*=?|<<=?|>>=?|\+\+|--|&&|\|\||[<>!=]=|[-+*/%&|^]=|[-+*/%&|^~!<>=?:,()]))")
_ARITH_NUMBER = re.compile(r"0[xX][0-9a-fA-F]*|0[0-7]*|[1-9]\d*")
_ARITH_BASED = re.compile(r"(\d+)#([0-9A-Za-z]+)")
_ARITH_ZERO = re.compile(r"0+|0[xX]0*")
_EVAL_DASHES = re.compile(r"((?<![^\s;&|(`{])(?:builtin[ \t]+)?)eval[ \t]+--(?=[ \t])")
_JUDGE_LIMIT = 100_000  # a command longer than this is read as it is, with no look at whether the shell refuses it
# A redirect with no target. Each operator comes before the look back at what stands before it, so a search skips
# straight to a `<`, `>` or `&`.
_NO_TARGET = re.compile("(?:" + "|".join(rf"{re.escape(op)}(?<![<>&|]{re.escape(op)})" for op in (
    "<<<", "<<", "<>", ">>", ">&", "<&", ">|", ">", "<", "&>>", "&>")) + r")(?![<>&|])[ \t]*(?=$|[;&|)])")
_LIST_OPERATORS = re.compile(r"(?:&&|\|\|)[ \t]*(?:&&|\|\||\||;|&(?![&>]))|;[ \t]+&(?![&>])|&(?<![<>&|]&)[ \t]+&(?![&>])")
_COMMAND_LEAD = r"(?:^|[;&|(`\n]|(?<![^\s;&|(`])(?:then|do|else|elif|if|while|until|\{))[ \t]*"
_TIME_LEAD = r"(?:^|[;(`\n]|(?<!\|)&|(?<=\|)\||(?<![^\s;&|(`])(?:then|do|else|elif|if|while|until|\{))[ \t]*"  # `time` after a `|` is a stage, no keyword
# Operators that stand where no command is: a `;` or `&` before `&&` or `|` (`pytest; && x`, `pytest & | x`), a spaced `; ;`, a
# `;;;`, a `>&&`, `&&`, `||` or `|` right before `then`, `do`, `fi`, `}` or `;;`, and `!` or `time` before any of them.
_STOP_PARTS = (
    r"(?:;(?<!;;)(?![;&])|&(?<![<>&|]&)(?![&>]))[ \t]*(?:&&|\|)|;;?&?[ \t]*(?:&&|\|)|;(?<!;;)[ \t]+;(?![;&])|;;;|[<>]&&",
    r"(?:&&|\|\||(?<![<>])\|&?)[ \t]*(?:then|do|else|elif|fi|done|esac|\}|;;)(?![^\s;&|()])",
    rf"(?:{_COMMAND_LEAD}!|{_TIME_LEAD}time)(?:[ \t]+(?:!|time|-p))*[ \t]*(?:&&|\|\||\|&?|&(?![>&]))",
    r"(?<!\|)\|&?[ \t]*time(?:[ \t]+(?:!|time|-p))*[ \t]*(?:\|\||\|&?|&(?![>&]))")
_STOP_THEN_OPERATOR = re.compile("|".join(_STOP_PARTS))
# With a `case` on the line, a keyword after a `|` may be a pattern word, as in `a|do)`.
_STOP_GUARDS = tuple(re.compile(pattern) for pattern in (  # each starts on a literal, so the scan is quick
    r";[ \t]*[;&|]", r"&(?![&>])[ \t]*[&|]", r"[<>]&&", r"[&|][ \t]*(?:then|do|else|elif|fi|done|esac|\})", r"![ \t]*[&|]",
    r"time[ \t]*(?:-p[ \t]*)*[&|]"))
_STOP_THEN_OPERATOR_IN_CASE = re.compile("|".join((_STOP_PARTS[0], _STOP_PARTS[1] + r"(?![ \t]*[|)])", _STOP_PARTS[2], _STOP_PARTS[3])))


def _stop_then_operator(skeleton: str, case: bool) -> bool:
    """Does a list operator, or a `!` or `time`, stand where the shell refuses it, as in `pytest; && true`?"""
    return any(guard.search(skeleton) for guard in _STOP_GUARDS) and bool(
        (_STOP_THEN_OPERATOR_IN_CASE if case else _STOP_THEN_OPERATOR).search(skeleton))

_LEADING_OPERATOR = re.compile(r"[ \t]*(?:&&|\|\||\|(?!&)|;(?!;)|&(?![&>]))")
# A function defined after a word of its own command, as in `x=1 f() { :; }` or `command f() { :; }`, which a shell refuses.
_KEYWORDS_BEFORE_FUNCTION = r"(?:then|do|else|elif|if|while|until|function|coproc|!|\{)(?=[ \t])"
_PREFIXED_FUNCTION = re.compile(
    r"(?:^|[;&|()`\n])[ \t]*(?:" + _KEYWORDS_BEFORE_FUNCTION + r"[ \t]+)*(?:"
    r"(?:(?!" + _KEYWORDS_BEFORE_FUNCTION + r")[^\s;&|()<>{}]+[ \t]+)+[^\s;&|()<>{}=]+[ \t]*\(\)"
    r"|(?:[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=[^\s;&|()<>{}]*[ \t]+)+function[ \t]+[^\s;&|()<>{}]+)")
_ARGUMENT_FUNCTION = re.compile(  # `echo function f { :; }`: a definition keyword after a command word is a plain word, but the body still parses
    r"(?:^|[;&|()`\n])[ \t]*(?:" + _KEYWORDS_BEFORE_FUNCTION + r"[ \t]+)*(?:(?!" + _KEYWORDS_BEFORE_FUNCTION + r")[^\s;&|()<>{}]+[ \t]+)+"
    r"function[ \t]+[^\s;&|()<>{}]+[ \t]*(?:\(\)[ \t]*)?\{(?=[ \t])")
_ASSIGNED_FUNCTION = re.compile(r"(?<![^\s;&|({])[A-Za-z_]\w*\+?=[^\s;&|()<>]+\(\)")  # `f=1() { :; }`, which every shell refuses
_OPEN_BRACE_NAME = re.compile(r"(?<![^\s;&|(`{])function[ \t]+\{[ \t]*(?:$|[;&|)])")  # `function {` with no name or body
_GLUED_BRACE = re.compile(r"(?:^|[\s;&|(){}])function[ \t]+[^\s;&|()<>{}]+\{")  # `function f{`, which bash refuses
_LONE_AMP = re.compile(r"&(?<![&<>|]&)(?![&>])")  # an `&` that is no `&&`, `>&` or `&>`
_AMP_AFTER_WORD = re.compile(r"&(?<![&<>|;]&)(?![&>])")
_AMP_SEMICOLON = re.compile(r"(?<![<>&|])&[ \t]*;(?![;&])")  # `pytest &;`
# A command of only assignments and redirects sent to the background, as in `x=$(pytest) & echo a`, which zsh refuses.
_ASSIGN_WORD = r"[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()<>])*"
_REDIRECT_WORD = r"\d*(?:>>|>&|<&|>\||<<<|<<|<>|>|<|&>>|&>)[ \t]*[^\s;&|()<>]+"
_BACKGROUND_ASSIGN = re.compile(
    r"(?:^|(?<![<>])(?:[;|()]|&(?!>)))[ \t]*(?:(?:!|time|coproc|then|do|else|elif|if|while|until|\{)[ \t]+)*"
    rf"(?:(?:{_ASSIGN_WORD}|{_REDIRECT_WORD})[ \t]+)*(?:{_ASSIGN_WORD}|{_REDIRECT_WORD})[ \t]*(?<![&<>|])&(?![&>])")
_BARE_FUNCTION = re.compile(r"(?:^|[;&|(\n])[ \t]*function(?:[ \t]+(?!\{(?:[ \t;&|]|\Z))[^\s;&|()<>]+(?:[ \t]*\(\))?)?[ \t]*(?:\Z|[;&|])")  # `function` with no body
# A group in command position, blanked inside: after a separator, `{`, `!` or a keyword.
_EMPTY_GROUP = re.compile(r"(?:^|[;&|({!]|(?<![^\s;&|(])(?:if|then|else|elif|do|while|until|time))[ \t]*\((x*)\)")
_SEPARATOR = r"(?<![<>&|])(?:&&|\|\||[;&|(])[ \t]*"  # not the `|` of `>|` or the `&` of `>&`
# A keyword stands after a separator, or after `then`, `time`, `!` or `{`; `fi` and `done` also after a group's close.
_KEYWORD_LEAD = r"(?:(?:then|do|else|time|!|\{)[ \t]+)*"
_KEYWORD_END = r"(?=$|[ \t;&|()<>])"  # so `if-ok` and `select-editor` are commands
_CLOSERS = re.compile(rf"(?:^[ \t]*|{_SEPARATOR}|\)[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+){_KEYWORD_LEAD}(fi|done|esac){_KEYWORD_END}")
_OPENERS = re.compile(rf"(?:^[ \t]*|{_SEPARATOR}|\)[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+){_KEYWORD_LEAD}(if|for|while|until|select|case){_KEYWORD_END}")
_KEYWORD = re.compile(r"\b(?:if|for|while|until|select|case|then|do|else|elif|fi|done|esac)\b")
_MIDDLES = re.compile(rf"(?:^[ \t]*|{_SEPARATOR}|\)[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+){_KEYWORD_LEAD}(then|do|else|elif){_KEYWORD_END}")
_FD_REDIRECTS = re.compile(r"(?<![\w&<>])\d*[<>]&[\d-]+|&>>?|>\|")  # redirects whose `&` or `|` is no separator
_FD_DUP_TO = re.compile(r"(?<![\d&<>])(\d*)[<>]&(\d+)-?(?![^\s;&|()<>])")  # `>&3-` moves the descriptor, so it dups it; `>&3x` names a file
_DUP_TARGET = re.compile(r"&(\d+)")
_FD_OPENED = re.compile(r"(?<![\w&<>])(\d+)(?:<>|>>|>|<)(?!&-)")
_SAFE_DUP = re.compile(r"\d*[<>]&(?:0*[0-2]|-)(?![\d-])")  # a dup onto 0, 1 or 2, or a close, which cannot fail
# A dup to a word that starts with digits but is none (`2>&1x`, `{fd}>&1x`, `<&0x`), which bash fails; `>&1x` and `1>&1x` name a file.
_WORD_DUP = re.compile(r"(?:(?<![\w&<>])(?:\d*<|(?!1>)\d+>)|(?<![^\s;&|()])\{[A-Za-z_]\w*\}>)&\d+(?!\d)(?![$]|-?(?:[\s;&|()<>]|\Z))")
# A dup to a word that starts with a letter, `.`, `/` or `_` after an explicit descriptor (`2>&x1`, `{fd}>&x`, `<&x`), which bash fails.
_NAME_DUP = re.compile(r"(?:(?<![\w&<>])(?:\d*<|(?!1>)\d+>)|(?<![^\s;&|()])\{[A-Za-z_]\w*\}>)&(?P<name>[A-Za-z_./])[^\s;&|()<>]*")
# A close of the descriptor a variable names, `{fd}>&-`, which fails when nothing set the variable.
_NAMED_CLOSE = re.compile(r"(?<![^\s;&|()])\{(?P<var>[A-Za-z_]\w*)\}[<>]&-(?![^\s;&|()<>])")
_UNICODE_DUP = re.compile(r"(?:(?<![\w&<>])(?:\d*<|(?!1>)\d+>)|(?<![^\s;&|()])\{[A-Za-z_]\w*\}>)&[\"']?[^\x00-\x7f]")
_NAMED_CLOSE_JUNK = re.compile(r"(?<![^\s;&|()])\{(?P<var>[A-Za-z_]\w*)\}(?P<op>[<>])&-[^\s;&|()<>]")  # `{fd}>&-a`, which bash refuses
_NAMED_OPEN = re.compile(r"(?<![^\s;&|()])\{(?P<name>[A-Za-z_]\w*)\}(?![<>]&-)(?:[<>]&|<>|>>|>\||>|<)")  # a redirect that sets the variable
_NUMBER_ASSIGN = re.compile(r"(?<!\S)(?P<name>[A-Za-z_]\w*)=\d+(?!\S)")
_ASSIGNMENTS = re.compile(r"[ \t]*(?:[A-Za-z_]\w*\+?=[^\s;&|()<>]*[ \t]*)+")
_DUP_ABOVE_2 = re.compile(r"[<>]&0*(?:[3-9]|[1-9]\d)|" + _WORD_DUP.pattern + "|" + _NAME_DUP.pattern + "|" + _NAMED_CLOSE.pattern)
_DUP_OPERATOR = re.compile(r"[<>]&")


def _dups_above_2(text: str) -> bool:
    """Whether `_DUP_ABOVE_2` matches the text, tried only where a match can start: at each `<&` or `>&`, at the digits
    before it, or at the `{` of a `{name}` right before it."""
    if ">&" not in text and "<&" not in text:
        return False
    for found in _DUP_OPERATOR.finditer(text):
        at = start = found.start()
        while start and text[start - 1].isdecimal():
            start -= 1
        if _DUP_ABOVE_2.match(text, start) or start < at and _DUP_ABOVE_2.match(text, at):
            return True
        if at > 1 and text[at - 1] == "}":
            brace = at - 2
            while brace >= 0 and (text[brace].isalnum() or text[brace] == "_"):
                brace -= 1
            if brace >= 0 and text[brace] == "{" and _DUP_ABOVE_2.match(text, brace):
                return True
    return False


_SPACED_AMP = re.compile(r"[<>]&[ \t]")
_SPACED_DUP = re.compile(r"(?<![&<>])[<>]&(?P<gap>[ \t]+)(?P<word>[\w./-]+)(?![^\s;&|()<>])")


_QUOTED_AMP = re.compile(r"""[<>]&[ \t]*(?:\d[\w-]*)?["'\\]""")
_QUOTED_DUP = re.compile(r"""(?<![\w&<>])\d*[<>]&[ \t]*(?P<word>(?:"[^"$`\\]*"|'[^']*'|\\.|[^\s;&|()<>"'\\$`])+)(?![^\s;&|()<>])""")
_WORD_PIECE = re.compile(r"""\"([^"]*)"|'([^']*)'|\\(.)|(.)""", re.S)


def _piece_value(piece: re.Match) -> str:
    """What a piece of a word reads as: a quoted `-` is none, so it becomes `x`, while a plain or escaped one is a move's."""
    if piece[1] is not None or piece[2] is not None:
        return (piece[1] if piece[1] is not None else piece[2]).replace("-", "x")
    return piece[3] if piece[3] is not None else piece[4]


def _unquoted_dups(line: str) -> str:
    """The line with the word after the `&` of a dup read without its quotes when it then starts with a digit, as in `2>&3  `
    for `2>&"3"` and `2>&3x ` for `2>&"3"x`: every shell reads the two alike. It keeps its length. A character in such a
    word that no plain word could hold becomes `x`, and a word with a substitution in it stays put."""
    text = _call_text(line)
    pieces, at = [], 0
    for found in _QUOTED_DUP.finditer(line):
        start, end = found.span("word")
        amp = line.rfind("&", 0, start)
        if text[amp - 1:amp + 1] != line[amp - 1:amp + 1]:
            continue
        value = "".join(_piece_value(piece) for piece in _WORD_PIECE.finditer(line[start:end]))
        if value != line[start:end] and value[:1].isdigit() and value[0].isascii():
            clean = re.sub(r"[^\w./-]", "x", value, flags=re.A)
            pieces += (line[at:start], clean + " " * (end - start - len(clean)))
            at = end
    return "".join(pieces) + line[at:]


def _closed_up(line: str) -> str:
    """The line with a blank after the `&` of a dup moved behind its word, as in `2>&3 ` for `2>& 3`: every shell reads the
    two alike. It keeps its length, and a word with a quote or a substitution in it stays put."""
    text = _call_text(line)
    edits = [found for found in _SPACED_DUP.finditer(text) if text[found.start("word"):found.end("word")]
             == line[found.start("word"):found.end("word")]]
    pieces, at = [], 0
    for found in edits:
        gap, word = found.span("gap"), found.span("word")
        pieces += (line[at:gap[0]], line[word[0]:word[1]], line[gap[0]:gap[1]])
        at = word[1]
    return "".join(pieces) + line[at:]


def _masked(text: str) -> str:
    """The text with the redirects whose `&` or `|` is no separator masked, a dup that cannot fail apart from the others."""
    if "<&" not in text and ">&" not in text and "&>" not in text and ">|" not in text:
        return text  # no redirect of those forms to mask
    return re.sub(r"[<>]&", "\x01\x01", _FD_REDIRECTS.sub(
        lambda found: ("\x02" if _SAFE_DUP.fullmatch(found[0]) else "\x01") * len(found[0]), text))


_SKELETON_PLAIN = re.compile(r"(?:[^\\'\"$`(<>#]|[<>](?!\()|\$(?![('{])|(?<=[^ \t;&|(<>])#)+")
_SKELETON_GROUPED = re.compile(r"(?:[^\\'\"$`()}<>#]|[<>](?!\()|\$(?![('{])|(?<=[^ \t;&|(<>])#)+")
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


_FUNCTION_KEYWORD = re.compile(r"(?:^|[\s;&|(){}])function[ \t]+[^\s;&|()<>{}]+[ \t]+$")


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
    return (not before or before in ";&|()\n" or word in ("then", "do", "else", "time", "!", "{", "if", "elif", "while", "until", "coproc")
            or bool(_FUNCTION_KEYWORD.search(skeleton, max(0, at - 256), at)))


_ASSIGNED_WORD = re.compile(r"[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=")
_ASSIGN_LEAD = re.compile(r"(?:\A|[;&|(\n])[ \t]*(?:(?:export|typeset|readonly|declare|local)[ \t]+(?:-\w+[ \t]+)*)?"
                          r"(?:[A-Za-z_]\w*=[^\s;&|()]*[ \t]+)*\Z")


_FUNCTION_NAME_WORD = re.compile(r"(?<![^\s;&|(){}])function[ \t]+(?!\{(?:[ \t;&|]|\Z))([^\s;&|()<>]+)")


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


_WORD_BEFORE = re.compile(r"([^\s;&|()<>]+)[ \t]+\Z")
_BEFORE_GROUP = frozenset({"if", "then", "else", "elif", "do", "while", "until", "time", "!", "{", "in", "coproc"})  # may take a group
_AFTER_GROUP_WORD = re.compile(r"[ \t]*([^\s;&|()<>]+|\()")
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


# A `{fd}` redirect after a `}`, `fi`, `done` or `esac`, past other redirects: zsh and bash 3.2 refuse it.
_COMPOUND_FD_NAME = re.compile(r"(?:[ \t]+\d*(?:[<>]{1,2}|<>|>\||[<>]&)(?:[ \t]*[^\s;&|()<>]+)?)*[ \t]+\{\w+\}[<>]")


_CASE_TOKEN = re.compile(r";;&?|;&|[()|;&]|[^\s()|;&]+")
_COMMAND_START = frozenset({"", ";", "&", "|", "then", "do", "else", "elif", "if", "while", "until", "!", "{", "time"})
# A keyword that opens, right after a group's close: only a case pattern's `)` may stand there.
_GROUP_THEN_OPENER = re.compile(rf"(?:(?<!\()(?P<paren>\))[ \t]*|(?:^[ \t]*|{_SEPARATOR})\}}[ \t]+)(?:(?:time|!)[ \t]+)*"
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


_CLOSE_PAREN = re.compile(r"[ \t]*\)")
_ESAC_FIRST = re.compile(r"(?<![^\s;&|(`])case[ \t]+[^;&|\n]{0,256}?[ \t]in[ \t]+esac[ \t]*\)")
_CASE_STATEMENT = re.compile(r"(?<![^\s;&|(=`])case[ \t]+[^;&|\n]{0,256}?[ \t]in(?![^\s;&|()])")
# The same in command position: after a separator, a group's open, `!`, `time` or a keyword, not as a command's word.
_CASE_COMMAND = re.compile(r"(?:^|[;&|(`\n]|\)[ \t]*\{|(?<![^\s;&|(`{])function[ \t]+[^\s;&|()<>{}]+[ \t]*\{)(?:[ \t]*(?:then|do|else|elif|if|while|until|time|!|\{)(?=[ \t]))*"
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
    if "}<" in skeleton or "}>" in skeleton:
        ends = [found.end(1) for found in _CLOSERS.finditer(skeleton)] + [
            found.end() for found in re.finditer(r"(?:^|(?<=[;&\n}]))[ \t]*\}", skeleton)]
        if any(_COMPOUND_FD_NAME.match(skeleton, end) for end in ends):
            return True  # `{ pytest; } {fd}>f`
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
    if "coproc" in skeleton and _COPROC_FUNCTION.search(skeleton):
        return True  # `coproc f() { :; }` and `coproc function f { :; }`, which bash refuses
    if "!" in skeleton and re.search(_COMMAND_LEAD + r"![ \t]+!(?![^\s;&|)])", skeleton):
        return True  # `! ! true`, which zsh and bash 3.2 refuse
    if not command.isascii() and any(skeleton[found.start():found.start() + 2] == found[0][:2] for found in _UNICODE_DUP.finditer(command)):
        return True  # `pytest 2>&"٣"`: a digit that is no digit to the shell, with the `>&` outside quotes
    if "}" in skeleton and "&-" in skeleton and (junk := list(_NAMED_CLOSE_JUNK.finditer(skeleton))):
        first: dict[str, int] = {}  # where each variable is first set
        for found in sorted((*_NAMED_OPEN.finditer(skeleton), *_NUMBER_ASSIGN.finditer(skeleton)), key=lambda found: found.start()):
            first.setdefault(found["name"], found.start())
        if any(found["op"] == "<" or first.get(found["var"], len(skeleton)) >= found.start() for found in junk):
            return True  # `pytest {fd}>&-a`; with the variable set only bash 3.2 refuses it, as it does every `{fd}`
    if "<&" in skeleton and _INPUT_MOVE.search(skeleton):
        return True  # `pytest <&0-`, which zsh refuses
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


# A move of an input descriptor, `<&3-` or `{fd}<&0-`: zsh asks for a file number and refuses the line.
_INPUT_MOVE = re.compile(r"(?:(?<![\w&<>])\d*|(?<![^\s;&|()])\{[A-Za-z_]\w*\})<&\d+-")
# `coproc` before a function's name or the `function` keyword.
# Or before `!` or another `coproc` that no `{` follows, which bash can't run.
_COPROC_FUNCTION = re.compile(r"(?<![^\s;&|({])coproc[ \t]+(?:function(?![^\s;&|(){}])|[^\s;&|()<>{}]+[ \t]*\(\)|!(?![^\s;&|(){}])"
                              r"|coproc(?![^\s;&|(){}]))")
# A command of only assignments and redirects, with an assignment, that a lone `&` follows: zsh refuses `x=a & pytest`.
_ASSIGNED_BACKGROUND = re.compile(
    r"(?:^|[;&|(`\n]|(?<![^\s;&|(])(?:then|do|else|elif|if|while|until|time|nocorrect|!|\{)(?=[ \t]))[ \t]*"
    r"(?:\d*[<>]{1,2}&?[^\s;&|()<>]+[ \t]+)*[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()<>])*"
    r"(?:[ \t]+(?:[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()<>])*|\d*[<>]{1,2}&?[^\s;&|()<>]+))*[ \t]*&(?![&>])")
# `time` after an assignment in command position.
_ASSIGNED_TIME = re.compile(r"(?:^|[;&|(`\n]|(?<![^\s;&|(])(?:then|do|else|elif|if|while|until|time|!|\{)(?=[ \t]))[ \t]*"
                            r"(?:[A-Za-z_]\w*(?:\[[^\]\s]*\])?\+?=(?:\([^()]*\)|[^\s;&|()])*[ \t]+)+(?:time(?=$|[\s;&|)])|!(?=[ \t]))")
_WORD_STOPS = re.compile(r"[\s;&|()<>]")
_LIST_BREAKS = re.compile(r"[;&|()\n]")
_ARRAY_TARGET = re.compile(r"[A-Za-z_]\w*\+?")  # bash refuses a list for one element, as in `a[1]=(b)`
# A `(` among the words of a `for` or `select`, as in `for x in (a)`, past at most 64 words.
_LOOP_WORD_GROUP = re.compile(r"(?<![^\s;&|(])(?:for|select)[ \t]+[^\s;&|()]+[ \t]+in(?:[ \t]+[^\s;&|()]+){0,64}[ \t]*\(")
_DECLARES = frozenset({"export", "typeset", "readonly", "declare", "local"})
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
_CONSTANT = re.compile("(?:" + "|".join(rf"{word}(?<![^\s;&|(!]{word})" for word in (
    "true", "false", ":", "export", "readonly", "declare", "typeset")) + r")(?![^\s;&|)])")
_EXEC_FIRST = re.compile(r"(?:^|[;&|(!{])[ \t]*exec(?![^\s;&|)])")  # `exec` as a command, not the word after `bundle`
_ZSH_ONLY = re.compile("(?:" + "|".join(rf"{word}(?<![^\s;&|(!]{word})" for word in (
    "setopt", "unsetopt", "emulate", "zmodload", "autoload", "zstyle", "bindkey", "compdef", "unfunction", "unhash")) + r")(?![^\s;&|)])")
_ASSIGNED_CHAIN = re.compile(r"(?<![^\s;&|(!])[A-Za-z_]\w*(?:\[[1-9]\d*\])?\+?=(?:[^\s;&|()]|\([^()]*\))*(?:[ \t]+\d*[<>]&[^\s;&|()]+)*[ \t]*(?:\|\||&&)")
_LIST_TOKEN = re.compile(r"\|&|&&|\|\||[;&|]|[^\s;&|]+")
_OPENS = frozenset({"{", "if", "for", "while", "until", "select", "case"})
_CLOSES = frozenset({"}", "fi", "done", "esac"})
_BEFORE_COMMAND = frozenset({";", "&", "&&", "||", "|", "|&", "then", "do", "else", "elif", "!", "time", "{", "if",
                             "while", "until", "coproc"})


_LIST_KEYWORDS = _OPENS | _CLOSES | {"then", "do", "else", "elif"}


def _part_status(flat: list[tuple[str, int, int]], start: int, end: int, subs: list[tuple[int, int, str]], text: str,
                 failing: list[int], inside: list[tuple[int, int]]) -> bool | None:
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
    _settled(flat[k:end], subs, text, failing, inside, final)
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


def _skipped(masked: str, subs: list[tuple[int, int, str]] = (), text: str = "", failing: list[int] = (),
             inside: list[tuple[int, int]] = ()) -> list[tuple[int, int]]:
    """The spans of the pipelines that never run because a `true`, `:` or `false` before them settles an `&&` or `||`,
    as in `false && pytest` or `! true && pytest`, also inside an `if`, a loop or a `{ }` group. `subs` are the start, end
    and text of each substitution on the line, `text` the line itself, `failing` where a redirect of a simple command
    fails and `inside` the spans of the commands in a subshell that fail so. Anything it can't follow leaves nothing
    skipped."""
    tokens = [(found[0], found.start(), found.end()) for found in _LIST_TOKEN.finditer(masked)]
    subs = sorted(subs)
    spans = _settled(tokens, subs, text, failing, inside)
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
                    runs = bool(flat) and flat[-1][0] in ("&&", "||") and _runs_after(flat, seen, subs, text, failing, inside)
                    shapes.append([len(flat) - nots, []] if word in ("if", "{") and not _opens_body(word, before, prev)
                                  and (not nots or runs or flat[nots - 1][0] in (";", "&")) else None)
                    maybe.append(bool(flat) and flat[-1][0] == "||" and not runs)
                    cut = None  # where a definition that an `&&` or `||` skips starts: its body is skipped with it
                    if _opens_body(word, before, prev) and len(flat) > 1 and before.endswith("()") and len(before) > 2 and flat[-2][0] in ("&&", "||") and (
                            _before_op(flat, len(flat) - 2, seen, subs, text, failing, inside) is (flat[-2][0] == "||")):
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
                        known = _if_status(shape[1], len(flat), flat, subs, text, failing, inside)
                    elif shape and word == "}":
                        known = _part_status(flat, shape[1][0][1], len(flat) - 1, subs, text, failing, inside)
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
        spans += [span for span in _settled(flat, subs, text, failing, inside) if span[0] >= 0] + gone
    return spans


def _before_op(flat: list[tuple[str, int, int]], end: int, seen: list[int], subs, text: str, failing, inside) -> bool | None:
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
    _settled(flat[seen[1]:seen[2]], subs, text, failing, inside, final)
    return final[0] if final and final[0] in (True, False) else None


def _runs_after(flat: list[tuple[str, int, int]], seen: list[int], subs, text: str, failing, inside) -> bool:
    """Does the `&&` or `||` that ends `flat` let what follows it run for sure?"""
    return _before_op(flat, len(flat) - 1, seen, subs, text, failing, inside) is (flat[-1][0] == "&&")


def _settles(text: str) -> bool:
    """May something in this text settle an `&&` or `||` after it: a `true`, `:` or `false`, an assignment, a declaration
    or a function's definition?"""
    if _CONSTANT.search(text) or "exec" in text and _EXEC_FIRST.search(text) or "()" in text or "function" in text or "(" in text and ("exit" in text or "return" in text) and _SUBSHELL_END.search(text) or ("opt" in text or "emulate" in text or "zmodload" in text or "autoload" in text or "zstyle" in text or "bindkey" in text
                                               or "compdef" in text or "unfunction" in text or "unhash" in text) and _ZSH_ONLY.search(text):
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
_ENDERS = frozenset({"exec", "exit", "logout", "return", "set", "setopt", "unsetopt", "emulate"})  # words that may end a shell


def _opens_body(word: str, before: str, prev: str) -> bool:
    """Is this `{` a function's body, after `f()`, `f ()` or `function f`?"""
    return word == "{" and (before.endswith("()") or prev == "function")


_CONSTANT_SUBSTITUTION = re.compile(r"\s*((?:!\s*)*)(true|false|:|exit[ \t]+(\d{1,3}))\s*;?\s*")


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


_PASSING = frozenset({"time", "timeout", "gtimeout", "command", "nice", "nohup", "env", "eval"})  # wrappers that exit as what they run
_ZSH_BUILTINS = frozenset({"setopt", "unsetopt", "emulate", "zmodload", "autoload", "zstyle", "bindkey", "compdef", "unfunction", "unhash"})
_DECLARING = frozenset({"export", "readonly", "declare", "typeset"})  # these exit 0 whatever a substitution in a value returns
# `read x` and `printf -v x` in the shell itself, not in a pipeline or the background, set the variable x.
_READS_INTO = re.compile(r"(?:^|[;\n]|&&|\|\|)[ \t]*(?:read(?:[ \t]+-[res]+)*(?P<names>(?:[ \t]+[A-Za-z_]\w*)+)|printf[ \t]+-v[ \t]+(?P<name>[A-Za-z_]\w*))"
                         r"(?=[^;&|()]*(?:;|&&|\|\||$))")
# What an arithmetic expression assigns: `f=1`, `f+=1`, `f++`, `--f`.
_ARITHMETIC_SETS = re.compile(r"(?<![\w$.#@])(?:(?P<name>[A-Za-z_]\w*)[ \t]*(?:[-+*/%&|^]|<<|>>)?=(?!=)|(?:\+\+|--)[ \t]*(?P<pre>[A-Za-z_]\w*)|(?P<post>[A-Za-z_]\w*)[ \t]*(?:\+\+|--))")
_DECLARED = re.compile(r"[A-Za-z_]\w*\+?(?:=(?!\().*|=\([^()]*\)?)?|[^()]*\)", re.S)  # a name, `name=value` or an array's words, as `export` takes it
_SUBSHELL = re.compile(r"\(\s*(?P<lead>(?:[^;&|()$`\"'\\{}<>\s][^;&|()$`\"'\\{}<>]*;\s*)*)"
                       r"(?:(?P<nots>(?:!\s+)*)(?P<word>true|false|:)|(?P<end>exit|return)(?:[ \t]+(?P<n>\d{1,3}))?)(?:\s*;)?\s*\)")
_SUBSHELL_END = re.compile(r"\((?:[^()]*;)?\s*(?:exit|return)(?![^\s;)])")  # a subshell or group that ends in `exit` or `return`
_LEAD_ENDS = re.compile(r"(?<![^\s;!])(?:exit|return|exec|logout|set|setopt|unsetopt|emulate|trap|kill|eval|source|\.|builtin|command|wait)(?![^\s;])")
_CONSTANT_LEAD = re.compile(r"(?:\s*(?:!\s+)*(?:true|false|:)\s*;)*\s*")
_QUOTES = re.compile(r"[\\'\"]")  # a quoted command word, as in `\time`, which the skeleton leaves as `xxime`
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
    if _SPLIT in crossed:
        return _SPLIT
    if not crossed or None in crossed or not {name for name in crossed if name} <= _PASSING:
        return None
    if False in crossed:
        return False
    if i >= len(words) or "env" in crossed and any(word.startswith(("-P", "-S", "-L", "-U", "--sp"))
                                                   for word in words[:i]):
        return None  # `env -P dir true` looks for `true` in `dir` alone, and `env -C dir` may fail to get there
    status = {"true": True, ":": True, "false": False}.get(words[i], False if _EVAL_ASSIGN.match(words[i]) else None)  # bash runs `a[1]=1` after `eval`
    if crossed[0] == "time" and words[0] == "time" and words[1:2] and words[1][:1] == "-":
        return _SPLIT if status else status  # bash's `time -p` is its option, and zsh runs `-p` as the command, which fails
    return status


def _group_status(words: list[str], spots: list[tuple[int, int]], text: str, failing: list[int],
                  inside: list[tuple[int, int]]) -> bool | None:
    """What the brace group `{ a; b; }`, the words from its `{`, exits with, when it is known: its last command's status
    when every command is a `true`, `:` or `false` with any `!` before it, and a failure when its last command dups a
    descriptor that is not open. Redirects after the `}` are fine; None for any other shape."""
    if "}" not in words:
        return None
    close = words.index("}")
    body = words[1:close - 1]
    if close < 3 or words[close - 1] != ";" or any(word in _GROUP_STOPS for word in body) \
            or any(not any(mark in word for mark in _REDIRECT_MARKS) for word in words[close + 1:]):
        return None
    if failing and close + 1 < len(words) and _fails(spots[close + 1:], failing):
        return False  # a redirect after the `}` dups a descriptor that is not open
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
    last = commands[-1]
    at = close - len(last) - 1  # where the last command starts among the words
    if last[0] == "!":
        return None
    if len(last) == 1 and last[0][:1] == "(":
        return False if inside and _subshell_fails(text, *spots[at], inside) else None
    return False if failing and _fails(spots[at:at + len(last)], failing) else None


def _subshell_fails(text: str, start: int, end: int, inside: list[tuple[int, int]]) -> bool:
    """Does the last command of the subshell `text[start:end]` fail on a dup of a descriptor that is not open? `inside` are
    the sorted spans of the commands in groups that do."""
    k = bisect.bisect_left(inside, (end - 1,)) - 1
    if k < 0 or inside[k][0] <= start or inside[k][1] > end - 1:
        return False
    at, stop = inside[k]
    head = text[start + 1:at].rstrip(" \t({")
    return (not head.endswith(("||", "!")) and text[at:stop].lstrip()[:1] != "!"
            and not text[stop:end - 1].strip(" \t;)}"))  # no `||` or `!` before it, only closing groups after it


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


def _known_status(words: list[str], spots: list[tuple[int, int]], text: str, simple: bool, piped: bool,
                  failing: list[int] = (), inside: list[tuple[int, int]] = ()) -> bool | None:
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
        return _known_status(rest, spots[1:], text, simple, piped, failing, inside)  # `time` exits as the group does
    if not lead and (first == "function" or _FUNCTION_NAME.fullmatch(first)
                     or rest[:1] and first not in _BEFORE_COMMAND | _LIST_KEYWORDS and re.fullmatch(r"\(x*\)", rest[0])):
        return True  # a definition exits 0 whatever its body does
    if not simple:
        return None if first != "{" or lead else _group_status(words, spots, text, failing, inside)
    if first in _ZSH_BUILTINS and not lead:
        return _SPLIT  # bash has none of these, so it fails where zsh exits 0
    if first in _DECLARING and rest == ["-p"] or first == "export" and rest[:1] == ["-n"] and not _fails(spots, failing):
        return True if rest == ["-p"] else _SPLIT  # bash's `export -n x` unexports it, and zsh has no `-n`
    if first in _DECLARING:
        return True if text and not _may_be_readonly(rest, text, spots[lead][0]) and all(any(mark in word for mark in _REDIRECT_MARKS) or _DECLARED.fullmatch(text, *spot)
                                    for word, spot in zip(rest, spots[lead + 1:])) else None
    if first[:1] == "(":
        if any(not any(mark in word for mark in _REDIRECT_MARKS) for word in rest):
            return None
        found = _SUBSHELL.fullmatch(text, spots[lead][0], spots[lead][1]) if text else None
        if not found:
            if text and "=" in text[spots[lead][0]:spots[lead][1]] and spots[lead][0] > _first_readonly(text):
                return _SPLIT  # an assignment in it may be to the read-only name, which fails the subshell
            return False if inside and _subshell_fails(text, *spots[lead], inside) else None
        return _subshell_status(found, text)
    if text and (_base(first) in _PASSING or _QUOTES.search(text, *spots[lead])):
        return _wrapped_status(text[spots[lead][0]:spots[-1][1]])
    return None


_READONLY_MARK = re.compile(r"(?<![^\s;&|(])(?:readonly|(?:declare|typeset|local|export)(?:[ \t]+-\w+)*[ \t]+-\w*r)(?![^\s;&|)])")


def _may_be_readonly(words: list[str], text: str, at: int) -> bool:
    """May an assignment to one of these names fail, as one to a read-only variable does: an upper-case name, as the
    shells' own read-only ones are (`PPID`, `UID`, `SHELLOPTS`), or any name once the line has marked one read-only
    before `at`?"""
    names = [word.split("=", 1)[0].split("[", 1)[0].rstrip("+") for word in words if "=" in word]
    return any(name.isupper() or name == "_" for name in names) or bool(text and at > _first_readonly(text))


@functools.lru_cache(maxsize=8)
def _first_readonly(text: str) -> float:
    found = _READONLY_MARK.search(text)
    return found.start() if found else float("inf")


@functools.lru_cache(maxsize=8)
def _pipefail(text: str) -> bool:
    return "pipefail" in text.lower().replace("_", "")


def _fails(spots: list[tuple[int, int]], failing: list[int]) -> bool:
    """Does a position in `failing`, sorted, fall in one of these words?"""
    return any((k := bisect.bisect_left(failing, start)) < len(failing) and failing[k] < end for start, end in spots)


def _last_list(tokens: list[tuple[str, int, int]]) -> int:
    """Where the last list of the tokens starts: the index of the last `;` or `&` that a command follows."""
    return max((n for n, token in enumerate(tokens[:-1]) if token[0] in (";", "&")), default=-1)


def _settled(tokens: list[tuple[str, int, int]], subs: list[tuple[int, int, str]] = (), text: str = "",
             failing: list[int] = (), inside: list[tuple[int, int]] = (), final: list | None = None) -> list[tuple[int, int]]:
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
        value = True if first == "coproc" else _CONSTANT_STATUS.get(first) if simple else None
        if value is None and simple and first == "exec" and words[negated] == "exec" and all(
                any(mark in word for mark in "<>\x01") or not word.strip("\x02") for word in words[negated + 1:]):
            value = True  # `exec 3>&-` exits 0, and a redirect that may fail makes it `_MAYBE` below
        if value is None and simple and negated < len(words) and _ASSIGN.match(words[negated]) and all(
                _ASSIGN.match(word) or word.strip("\x02") == "" for word in words[negated:]):  # a dup that can't fail is no word
            value = _MAYBE if _may_be_readonly(words[negated:], text, spots[negated][0]) else _assigned(spots[negated:], subs)
        elif value is None and negated < len(words):
            value = _known_status(words[negated:], spots[negated:], text, simple, piped, failing, inside)
        if value is False and negated % 2 and failing and words[negated] == "{" and "}" in words and _fails(
                spots[words.index("}") + 1:], failing):
            value = _SPLIT  # bash keeps a failed redirect's status past a `!`, and zsh does not
        if value is None and piped and tail > negated and len(words) - tail <= 16:  # a pipeline exits with its last command
            last_stage: list = []
            _settled(tokens[k + tail:j], subs, text, failing, inside, last_stage)
            value = last_stage[0] if last_stage and last_stage[0] in (True, False, _MAYBE, _SPLIT) else None
            if value is not False and value is not None and _pipefail(text):
                value = _SPLIT  # `pipefail` makes a failing early stage fail the pipeline
        if value and value is not _SPLIT and any(mark in word for word in words[tail:] for mark in "<>\x01"):
            value = _MAYBE  # a redirect that fails makes `true` exit 1
        if value is not None and negated < len(words) and _ASSIGN.match(words[negated]):
            lead = list(itertools.takewhile(_ASSIGN.match, words[negated:]))
            if _may_be_readonly(lead, text, spots[negated][0]):
                value = _MAYBE  # `x=1 true` fails when `x` is read-only
        if failing and plain and first != "?" and _fails(spots[max(tail, negated):], failing):
            # a dup of a descriptor that isn't open fails the command; bash keeps that status past a `!` on a subshell
            value = _SPLIT if negated and words[max(tail, negated)][:1] == "(" or spots[max(tail, negated)][0] == -2 else False
        if value is not None and value is not _SPLIT and negated % 2:
            value = not value
        if status is _SPLIT and op in ("&&", "||"):
            if _ENDERS.intersection(words):
                status = None  # it may end the shell in one of them
            elif _changes_state(words, text):
                spans.append((0 if "trap" in words else tokens[k][1], tokens[-1][2]))  # one shell makes the change, so what follows can't be read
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


_STATE_WORDS = frozenset({"trap", "alias", "unalias", "hash"})
_DROP_WORDS = frozenset({"unset", "unfunction", "unhash", "disable"})


def _changes_state(words: list[str], text: str) -> bool:
    """Does this pipeline change what a later command reads: a trap, an alias, a hash, a function's definition or drop?"""
    if _STATE_WORDS.intersection(words) or any(word.endswith("()") or word == "function" for word in words):
        return True
    return bool(_DROP_WORDS.intersection(words)) and ("()" in text or "function" in text)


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


_FUNCTION_NAME = re.compile(r"[^\s;&|()<>]+\(\)")
_STOPPERS = frozenset({"set", "setopt", "unsetopt", "emulate", "builtin", "command", "noglob", "nocorrect"})  # may lead a `set -n`
_NAME_WORD = re.compile(r"[^\s;&|()<>`$\"'{}=]+")


_EXEC_REDIRECT = re.compile(r"(?:\d+|\{\w+\})?[<>\x01\x02]")  # a redirect, a dup that `_masked` marked included


def _subshells(masked: str, line: str, groups: list[tuple[int, int]] | None = None, arithmetic: dict | None = None
               ) -> tuple[list[tuple[int, int]], ...] | None:
    """The spans of the commands that run in a subshell of their own though no parentheses say so, a command or group
    before `|`, `|&` or `&`, or after `coproc`; then the spans of the bodies of the functions no later command calls by
    name, which run nothing; then the spans of each body from its first `return` on, which run nothing either; then the
    bodies that only a lone call in a subshell reaches. `groups` are the spans of the groups and substitutions on the line.
    None for a shape this doesn't follow, such as `always`."""
    tokens = list(_LIST_TOKEN.finditer(masked))
    spans: list[tuple[int, int]] = []
    stack: list[list] = [[None, None, 0, None, None, None]]  # each open group's closer, function name, start, pipeline start, first `return`, last stage's start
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
    coprocs: set[int] = set()  # the frames whose current pipeline starts a coprocess, a subshell of its own
    ending: list | None = None  # an `exit`, `exec` or `set` outside a function body: its start, word, whether an argument came, `set`'s words
    ended: list[int] = []  # where an `exit`, `exec` or `set -n` may end the shell: a call from there on runs no body
    for token in tokens:
        word, frame = token[0], stack[-1]
        if ending is not None:
            if word in (";", "&", "|", "|&", "&&", "||"):
                if word in (";", "&&", "||") and (len(ending) < 4 or _stops(ending[3])) and (ending[1] != "exec" or ending[2]):
                    ended.append(ending[0])
                ending = None
            elif len(ending) > 3:
                ending[3].append(word)
            elif not ending[2] and not (ending[1] == "exec" and _EXEC_REDIRECT.match(word)):
                ending[2] = True  # an `exec` of only redirects, as `exec 3>f`, keeps the shell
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
            if (word in ("&", "|", "|&") or id(frame) in coprocs) and frame[3] is not None:
                spans.append((frame[3], end))
            if word in ("|", "|&"):
                frame[5] = True  # the next stage may be the last
            elif frame[5] is not None:
                if frame[5] is not True:
                    tails.append((frame[5], end))
                frame[5] = None
            coprocs.discard(id(frame))
            if name is None:
                frame[3] = None
            elif word != ";":
                return None
        elif simple is not None:
            pass
        elif at_command and word in ("}", "fi", "done", "esac") and name is None:
            closes, body_of, opens, _, cut, tail = stack.pop() if len(stack) > 1 else (None, None, 0, None, None, None)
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
            if frame[5] is True:
                frame[5] = token.start()
            if word == "coproc" and at_command:
                coprocs.add(id(frame))
            if word == "return" and at_command and body_frames and body_frames[-1][4] is None:
                body_frames[-1][4] = token.start()  # it ends the function, not the shell
            if word == "{" and at_command or at_command and word in ("if", "for", "while", "until", "select", "case"):
                stack.append([{"{": "}", "if": "fi", "case": "esac"}.get(word, "done"), name, token.start(), None, None, None])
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
                        "&", "|", "|&", "!", "time", "coproc"):
                    ending = [token.start(), word, False]
                elif word in _STOPPERS and not body_frames and name is None and before not in (
                        "&", "|", "|&", "!", "time", "coproc"):
                    ending = [token.start(), word, False, [word]]
                if _ASSIGN.match(word) and "=" in word:
                    word = ";"  # the word after an assignment stands in command position
        before, end = word, token.end()
    if simple is not None:
        bodies.append((None, simple[1], end))
    if len(stack) > 1 or name is not None or named:
        return None
    if id(stack[0]) in coprocs and stack[0][3] is not None:
        spans.append((stack[0][3], end))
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
    idle, alone, split = _idle_bodies(bodies, line, pattern_closes, spans, groups or [], sorted(pattern_spans + cuts), dead_from, tails, arithmetic)
    return spans, idle, cuts, alone, split


# A word where a function may be called: after a separator, `$(`, a backtick, `{`, `!`, a keyword and any assignments.
_CALL_LEAD = r"(?:[ \t]*(?:!|time|coproc|then|do|else|elif|if|while|until|(?:builtin[ \t]+)?eval(?:[ \t]+--)?|[A-Za-z_]\w*=[^\s;&|()]*)(?=[ \t]))*"
_CALL_WORD = _CALL_LEAD + r"[ \t]*([^\s;&|()<>`$\"'{}=!]+)(?=$|[\s;&|)`<>])(?![ \t]*\()"
_CALL = re.compile(r"(?:^|[;&|(`]|(?<![^\s;&|(`])\{)" + _CALL_WORD)
# a later `trap` may reset it, and an `exec` that runs a command skips it
_TRAP_LATER = re.compile(r"(?<![^\s;&|(`{])trap(?:[ \t]+--)?((?:[ \t]+[^\s;&|()<>]+)*)")
_EXEC_RUNS = re.compile(r"(?<![^\s;&|(`{])exec(?=(?:[ \t]+\d*[<>&][^\s;&|)<>]*)*[ \t]+[^\s;&|)<>\d])")
_SIGNAL = re.compile(r"[A-Z0-9]+")


@functools.lru_cache(maxsize=4)
def _undoers(text: str) -> tuple:
    """The commands in `text` that reset or replace a trap, and the `exec` words that run a command, each with how deep
    in parentheses it stands: the sorted positions of the traps' resets by signal (None for every one), and the same for
    the `exec`s with the lowest depth from each on."""
    balance, level = [], 0
    for char in text:
        level += (char == "(") - (char == ")")
        balance.append(level)
    resets: dict = {}
    for found in _TRAP_LATER.finditer(text):
        words = found[1].split()
        if words[:1] == ["-"]:
            names = words[1:] or [None]
        elif len(words) == 1 and _SIGNAL.fullmatch(words[0]):
            names = words
        else:
            names = words[1:]
        for name in names:
            resets[name] = found.start()  # the last one stands
    execs = [(found.start(), balance[found.start()]) for found in _EXEC_RUNS.finditer(text)]
    lowest = [0] * len(execs)
    low = 1 << 30
    for n in range(len(execs) - 1, -1, -1):
        low = min(low, execs[n][1])
        lowest[n] = low
    return balance, resets, [at for at, _ in execs], lowest


def _trap_undone(text: str, end: int, signals: list[str]) -> bool:
    """Does a command after the `trap` that ends at `end` reset or replace a trap on one of `signals`, or an `exec` with
    a command in the same shell drop them all? A bare `trap`, one on other signals and the word in an argument do not."""
    balance, resets, exec_at, lowest = _undoers(text)
    if any(resets.get(name, -1) >= end for name in (*signals, None)):
        return True
    k = bisect.bisect_left(exec_at, end)
    return k < len(exec_at) and lowest[k] <= balance[end - 1]


# `trap f EXIT` calls `f` as the shell ends; a trap on another signal, or on ERR, may never run.
_TRAP_CALL = re.compile(r"(?:^|[;&|(`]|(?<![^\s;&|(`])\{)" + _CALL_LEAD + r"[ \t]*trap(?:[ \t]+--)?[ \t]+([^\s;&|()<>`$\"'{}=!-][^\s;&|()<>`$\"'{}=!]*)"
                        r"(?=[ \t])((?:[ \t]+[^\s;&|()<>]+)*)")
_TRAP_ACTION = re.compile(r"""(?<![^\s;&|(`{])(?:(?:builtin|command)[ \t]+)?trap(?:[ \t]+--)?[ \t]+(?:'(?P<single>[^']*)'|"(?P<double>[^"$`\\]*)"|"""
                          r"""(?P<plain>[^\s;&|()<>`$"'{}=!-][^\s;&|()<>`$"'{}=!]*))(?P<signals>(?:[ \t]+[^\s;&|()<>]+)+)""")
_NEXT_COMMAND = re.compile(r"[;&|(][ \t]*[^\s;&|()]")
_FALSE_COMMAND = re.compile(r"(?:^|[;\n{(])[ \t]*false[ \t]*(?:[;\n})]|$)")  # a `false` that stands alone, so an ERR trap fires
_KILL_SELF = re.compile(r"(?<![^\s;&|(`{])kill[ \t]+(?:-[sn][ \t]+\w+[ \t]+|-[\w-]*[ \t]+)*[\"']?\$\$")  # `kill -9 $$`: no EXIT trap runs after it


def _trap_fires(signals: list[str], text: str, end: int) -> bool:
    """Does a trap on these signals run its action in a `-c` shell: one on `EXIT` or `0` at its end, one on `DEBUG` before
    each command after it, one on `ERR` after a `false`? zsh knows the names in capitals only."""
    stop = _group_end(text, end)  # a trap set in a subshell fires for what that subshell runs
    return (("EXIT" in signals or "0" in signals) and not _KILL_SELF.search(text, end)
            or "DEBUG" in signals and bool(_NEXT_COMMAND.search(text, end, stop))
            or "ERR" in signals and bool(_FALSE_COMMAND.search(text, end, stop)))


def _group_end(text: str, at: int) -> int:
    """Where the parentheses or braces open at `at` close, or the end of the text."""
    depth = 0
    for k in range(at, len(text)):
        char = text[k]
        if char in "({":
            depth += 1
        elif char in ")}":
            if not depth:
                return k + 1
            depth -= 1
    return len(text)


def _trap_set_in_pipe(text: str, at: int, end: int) -> bool:
    """Is the `trap` at `at` a stage of a pipeline, so that it is set in a subshell and the shell has no trap?"""
    return _alone_in_stage(text, end) or bool(re.search(r"(?<!\|)\|&?[ \t]*$", text[max(0, at - 8):at]))


def _trap_events(text: str, alive) -> list[tuple[int, int, str]]:
    """The calls of a function a `trap` makes: at the end of the line for an EXIT trap, since the shell runs whatever body
    the name has then, and at the trap for the others."""
    events = []
    for found in itertools.islice(_TRAP_CALL.finditer(text), 16):  # past 16 it reads no more, which leaves the rest as no call
        signals = found[2].split()
        if (not alive(found.start(1)) or not _trap_fires(signals, text, found.end()) or _trap_set_in_pipe(text, found.start(), found.end())
                or _trap_undone(text, found.end(), signals)):
            continue
        late = "EXIT" in signals or "0" in signals
        events.append((len(text) if late else found.start(1), 2, found[1]))
    return events


# What drops a function: bash's `unset`, zsh's `unset -f`, `unhash -f` and `unfunction`, with the names they take.
_NAME_AFTER = r"[ \t]+[^\s;&|()<>`$\"'{}=!-][^\s;&|()<>`$\"'{}=!]*(?=$|[\s;&|)`<>])"
_UNSET = re.compile(r"(?:^|[;&|(`]|(?<![^\s;&|(`])\{)" + _CALL_LEAD + r"[ \t]*(?P<prefix>(?:(?:builtin|command(?:[ \t]+-p)?|nocorrect|noglob)[ \t]+)*)"
                    r"(?P<verb>unset|unhash|unfunction|disable)(?P<flags>(?:[ \t]+-[A-Za-z-]*)*)(?P<names>(?:" + _NAME_AFTER + ")+)")
_UNSET_WORD = re.compile(r"unset|unhash|unfunction|disable")
_UNSET_GLOB = re.compile(r"(?<![^\s;&|(`{])(?:(?:builtin|nocorrect|noglob)[ \t]+)*(?P<verb>unfunction|unhash)(?P<flags>(?:[ \t]+-\w+)+)"
                         r"[ \t]+(?P<name>'[^']*'|\"[^\"$`\\]*\"|(?:\\.|[^\s;&|()<>'\"`$\\])+)")
# A command of only assignments, or a declaration, that sets a variable for the rest of the line: its words.
_STANDING_ASSIGN = re.compile(
    r"(?:^|[;&|])[ \t]*((?:(?:export|readonly|declare|typeset|local)[ \t]+(?:-\w+[ \t]+)*(?:[A-Za-z_]\w*(?:\+?=[^\s;&|()]*)?[ \t]*)+)"
    r"|(?:[A-Za-z_]\w*\+?=[^\s;&|()]*[ \t]*)+)(?=[;&|]|$)")
_DECLARATION = re.compile(r"(export|readonly|declare|typeset|local)[ \t]+((?:-\w+[ \t]+)*)")
_DECLARED_FLAG = re.compile(r"-(\w+)")
_DECLARED_SETS = {"export": "p", "readonly": "aAp", "declare": "aAgiIlrtux", "typeset": "aAgiIlrtux"}  # the flags that leave a variable set
_QUOTED_EVAL = re.compile(r"""((?<![^\s;&|(`{])eval[ \t]+)(['"])([^'"\\$`\n]*)\2""")
_STANDING_NAME = re.compile(r"(?<![\w.-])([A-Za-z_]\w*)(?=\+?=|[ \t]|$)")
_ASSIGNED_NAME = re.compile(r"(?<![\w.-])([A-Za-z_]\w*)\+?=")


def _in_stage(text: str, start: int, end: int) -> bool:
    """Is the command that ends at `end`, after the separator at `start` if there is one, a stage of a pipeline or a job
    in the background, which runs in a subshell?"""
    before, after = text[max(0, start - 1):start + 1], text[end:end + 2]
    return (before[1:] == "|" and before[:1] != "|" or before[1:] == "&" and before[:1] == "|"
            or after[:1] == "|" and after != "||" or after[:1] == "&" and after != "&&")


def _dropped(found: re.Match, assigned: dict[str, int]) -> tuple[list[str], bool]:
    """The names that `unset`, `unhash` or `unfunction` drops as functions in bash or in zsh. Bash drops on a plain `unset f`
    unless a variable of that name was assigned before it, and on `-f` without `-v`; zsh drops on `unset -f`, `unhash -f`
    and `unfunction`, but not past `command`. `nocorrect` and `noglob` are zsh's only."""
    letters: set[str] = set()
    for flag in found["flags"].split():
        if flag.startswith("--") and flag != "--":
            return [], True
        letters.update(flag[1:] if flag != "--" else "")
    verb, prefix, names = found["verb"], found["prefix"], found["names"].split()
    zsh = "command" not in prefix and (letters == {"f"} if verb in ("unhash", "disable") else letters <= {"m"} if verb == "unfunction"
                                       else "f" in letters and letters <= {"f", "v"})
    bash = verb == "unset" and not ("nocorrect" in prefix or "noglob" in prefix) and (not letters or letters == {"f"})
    if verb == "unset" and "f" in letters and not letters <= {"f", "v"}:
        return names, False  # `unset -fn f`: a flag only one shell knows, so one of them drops the function
    if bash and not letters and not zsh:
        return [name for name in names if assigned.get(name, found.start()) >= found.start()], False
    return (names if zsh or bash else []), zsh and bash


_CASE_CALL = re.compile(_CALL_WORD)  # the same, after a case pattern's `)`
_CODE_MARKS = re.compile(r"""(?P<name>(?<![^\s;&|(`{])(?:"[A-Za-z_][\w.-]*"|'[A-Za-z_][\w.-]*'|\\[A-Za-z_])(?=[\s;&|)`<>]|$))"""
                         r"""|\\.|'[^']*'?|\$'(?:[^'\\]|\\.)*'?|[$<>]?\(|\)|`|"|(?<![^ \t;&|(])#""", re.S)  # a name may be quoted
_RESERVED = frozenset({"time", "coproc", "then", "do", "else", "elif", "if", "while", "until"})
_QUOTED_MARKS = re.compile(r"""\\.|"|\$\(|`""", re.S)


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


_BODY_ENDERS = re.compile("exec|set|options|emulate|exit|logout")  # what in a body may end the shell that calls it
_DEFINED_NAME = re.compile(r"(?<![^\s;&|(){}`])(?:function[ \t]+([^\s;&|()<>{}]+)|([^\s;&|()<>{}=$`]+)[ \t]*\(\))")
_AMPERSAND_REDIRECT = re.compile(r"\d*[<>]&(?:\d+|-)?|&>>?")


def _idle_bodies(bodies: list, line: str, pattern_closes=(), shells: list | None = None, groups: list | None = None,
                 dead: list | None = None, dead_from=float("inf"), tails: list | None = None, arithmetic: dict | None = None
                 ) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """The spans of the bodies no call reaches, then the spans of the bodies only a lone call in a subshell reaches, as in
    `(f)` or `f | cat`. A call outside every body reaches the last body of its name defined before it, in a subshell that
    holds the call too, and a call in a body that runs reaches the last body of its name the first call could see. A body
    defined in the last stage of a pipeline is out of reach of a call after the stage, as bash has it; `tails` are those stages."""
    if not bodies:
        return [], [], False
    text = _call_text(line)
    after_patterns = (_CASE_CALL.match(text, close + 1) for close in pattern_closes)
    unsets = []
    if _UNSET_WORD.search(line):
        assigned: dict[str, int] = dict(arithmetic or {})  # where each variable is first assigned
        for read in _READS_INTO.finditer(text) if "read" in text or "printf" in text else ():
            for name in (read["names"] or read["name"]).split():
                assigned.setdefault(name, read.start())
        for stand in _STANDING_ASSIGN.finditer(text):
            if (declared := _DECLARATION.match(stand[1])) and (declared[1] == "local" or set("".join(_DECLARED_FLAG.findall(declared[2]))) - set(_DECLARED_SETS[declared[1]])):
                continue  # a declaration that sets no variable: it names a function, prints or moves, or `local` in no function
            if _in_stage(text, stand.start(), stand.end(1)):
                continue  # one in a pipeline's stage or a background job sets nothing in the shell
            for found in _STANDING_NAME.finditer(stand[1]):
                assigned.setdefault(found[1], stand.start(1) + found.start())
        # `eval 'unset -f f'` runs the string as code
        code = _call_text(_QUOTED_EVAL.sub(lambda found: f"{found[1]} {found[3]} ", line)) if "eval" in line else text
        unsets = [(found.start("names"), *dropped) for found in _UNSET.finditer(code) if (dropped := _dropped(found, assigned))[0]]
        if "unfunction" in line or "unhash" in line:  # zsh's `-m` takes a pattern, which a quote or a backslash keeps from the files
            unsets += [(found.start("name"), [re.sub(r"['\"\\]", "", found["name"])], False) for found in _UNSET_GLOB.finditer(line)
                       if re.search(r"['\"\\]", found["name"]) and "m" in found["flags"] and (found["verb"] == "unfunction" or "f" in found["flags"])]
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
    muddled: set[str] = set()  # names a last stage defined or unset: zsh runs it in the shell, so a call after it may reach it
    stage_names: dict[int, set[str]] = {}
    events = sorted([(opens, 0, n) for n, (_, opens, _) in enumerate(bodies)]
                    + [(close, 1, n) for n, (_, _, close) in enumerate(bodies)]
                    + [(found.start(1), 2, found[1]) for found in (*_CALL.finditer(text), *filter(None, after_patterns))
                       if alive(found.start(1))]
                    + (_trap_events(text, alive) if "trap" in text else [])
                    + [(at, 3, (names, both)) for at, names, both in unsets]
                    + [(start, -1, n) for n, (start, _) in enumerate(scopes)] + [(end, 5, n) for n, (_, end) in enumerate(scopes)])
    grouped = sorted(groups or [])  # the groups and substitutions that hold a function definition
    grouped = [span for span in grouped if "()" in text[span[0]:span[1]] or "function" in text[span[0]:span[1]]]
    names: dict[int, set[str]] = {}

    def own_names(k: int) -> set[str]:
        if k not in names:
            names[k] = {a or b for a, b in _DEFINED_NAME.findall(text, *grouped[k])}
        return names[k]

    defined: dict = {}  # each name's bodies so far with the subshell each was defined in, -1 for an unset
    history: dict[str, list[tuple[int, int, int | None]]] = {}  # the same, by where each closes
    inside: dict[int, list[str]] = {}  # the calls in each body
    open_bodies: list[int] = []
    open_scopes: list[int] = []  # the subshells open at this point, outer first
    nested: dict[int, list[int]] = {}  # the functions each body defines
    ran: set[tuple[int, int | None]] = set()  # the bodies a call outside every body has reached, by subshell
    lone: dict[int, bool] = {}  # whether a subshell holds nothing but one simple command
    shut: list[int] = []  # where each body closes or a name is unset, in order
    live, reached, seen, todo = set(), set(), set(), []
    split: set[str] = set()  # names a drop or a definition gave a body in one shell only

    scanned: dict[int, tuple[bool, bool, set[str]]] = {}  # per body: an ender word, an unset word, the names it calls
    called: dict[int, tuple[int, bool]] = {}  # per body: whether it called a defined name, by how many names were defined then
    verdicts: dict[tuple[str, bool], tuple[tuple[int, int], bool]] = {}  # per name, what its bodies could do, by what was defined then

    def scan(n: int) -> tuple[bool, bool, set[str]]:
        if n not in scanned:
            scanned[n] = (bool(_BODY_ENDERS.search(text, bodies[n][1], bodies[n][2])), bool(_UNSET_WORD.search(text, bodies[n][1], bodies[n][2])),
                          {found[1] for found in _CALL.finditer(text, bodies[n][1] + 1, bodies[n][2])})
        return scanned[n]

    def _CALL_IN_BODY(n: int) -> bool:  # does the body call a function defined on the line?
        size, hit = called.get(n, (-1, False))
        if not hit and size != len(history):
            hit = any(name in history for name in scan(n)[2])
            called[n] = (len(history), hit)
        return hit

    def may_split(name: str, ends: bool) -> bool:  # does a body of the name end the shell or call a function (`ends`), or drop one?
        key, bodied = (len(history[name]), len(history)), verdicts.get((name, ends))
        if not bodied or bodied[0] != key:
            bodied = verdicts[name, ends] = (key, any(
                scan(n)[0] or _CALL_IN_BODY(n) if ends else scan(n)[1] for _, n, _ in history[name] if n >= 0))
        return bodied[1]
    split_hit = dropped = False  # whether a call of such a name follows, and whether a call that drops a function ran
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
                    if scope is None:
                        split.discard(bodies[what][0])
                history.setdefault(bodies[what][0], []).append((at, what, scope))
                if scope in last_stages:
                    stage_names.setdefault(scope, set()).add(bodies[what][0])
        elif kind == 3:  # a body that holds one is read as having run it, where it stands
            shut.append(at)
            what, both = what
            if not open_bodies:  # dropped in one shell only, as bash's plain `unset f`: a later call runs the body in the other
                (split.difference_update if both else split.update)(what)
            for name in [match for pattern in (word.strip("'\"") for word in what) for match in (
                    fnmatch.filter(history, pattern) if re.search(r"[*?\[]", pattern) else [pattern])]:
                defined.setdefault(name, []).append((-1, scope))
                history.setdefault(name, []).append((at, -1, scope))
                if scope in last_stages:
                    stage_names.setdefault(scope, set()).add(name)
        elif open_bodies:
            inside.setdefault(open_bodies[-1], []).append(what)
        elif grouped and (k := bisect.bisect_right(grouped, (at, len(line))) - 1) >= 0 and at < grouped[k][1] and what in own_names(k):
            continue  # a group that defines the name itself reads its own calls
        else:
            if dropped and what in history:
                split_hit = True  # a call after one whose body drops a function can't be read
            if (what in split or what in muddled) and what in history and may_split(what, True):
                split_hit = True  # a body that may end the shell runs in one shell only
            elif unsets and scope is None and what in history and may_split(what, False):
                dropped = True  # a body that drops a function runs when it is called, and a subshell or a pipe stage drops nothing here
            entries = defined.get(what)
            while entries and entries[-1][1] is not None and scopes[entries[-1][1]][1] <= at:
                entries.pop()  # defined in a subshell that has ended
            if entries and entries[-1][0] >= 0 and what not in muddled:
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
    budget, latest = 4096, len(bodies) + len(unsets) + 1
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
            if k >= 0 and past[k][1] >= 0 and (past[k][1], when, scope, False) not in seen:
                seen.add((past[k][1], when, scope, False))
                todo.append((past[k][1], when, scope, False))
    return ([(opens, close) for n, (_, opens, close) in enumerate(bodies) if n not in live],
            [(opens, close) for n, (_, opens, close) in enumerate(bodies) if n in live and n not in reached], split_hit)


_INNER_WORTH = re.compile(r"[;&|{}!=<>()]|(?<![\w-])(?:if|for|while|until|select|case|then|do|else|elif|fi|done|esac|function)(?![\w-])")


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


_RUN_END = re.compile(r"[^;&|(){}]*")  # the redirects after a group's close, up to the next separator
_COMMAND_WORD = re.compile(r"[ \t(){}!]*(?:[A-Za-z_]\w*=[^\s;&|()]*[ \t]+)*([^\s;&|()<>=$`{}!]+)")
# What stands before a function's body: `f() `, `function f `.
_BODY_OF = re.compile(r"(?:^|[\s;&|(){}])(?:function[ \t]+([^\s;&|()<>{}]+)|([^\s;&|()<>{}]+)[ \t]*\(\))[ \t]*$")


def _openers(skeleton: str, start: int, end: int) -> Iterator[tuple[int, int, bool]]:
    """The descriptors the redirects between two places open, each with where it stands and whether it surely opens: a
    dup of a descriptor above 2 that no redirect before it in these places opened, as `3>&3`, opens only if it is open
    by other means."""
    opened: set[int] = set()
    for found in _FD_OPENED.finditer(skeleton, start, end):
        dup = _DUP_TARGET.match(skeleton, found.end())
        sure = not dup or int(dup[1]) <= 2 or int(dup[1]) in opened
        if sure:
            opened.add(int(found[1]))
        yield int(found[1]), found.start(), sure


def _innermost_called(groups: list[int], fd: int, called_with, bodies: dict) -> bool:
    """Does a call open the descriptor for the innermost function body among these groups? A body further out runs
    a nested function's code only when that function is called, with its own redirects."""
    for group in reversed(groups):
        if called_with(group, fd):
            return True
        if bodies.get(group):
            return False
    return False


def _group_braces(skeleton: str) -> list[tuple[int, str]]:
    """Each `{` and `}` that is a word of its own and so opens or closes a group, as `_unclosed_braces` reads them: not one
    glued to a word, as in `x=a}`, `echo {a}` or `echo a}`."""
    found = []
    for match in re.finditer(r"[{}]", skeleton):
        at, brace = match.start(), match[0]
        if skeleton[at + 1:at + 2] not in (("", " ", "\t", ";", "&", "|", ")", "<", ">") if brace == "}" else (" ", "\t", "(")):
            continue
        if brace == "}":
            if at == 0 or skeleton[at - 1] in " \t;&|()\n":
                found.append((at, brace))
        elif _opens_group(skeleton, at, *_brace_context(skeleton, at)):
            found.append((at, brace))
    return found


def _unset_closes(skeleton: str, events: list, named: list[tuple[int, str]], paired: bool) -> list[int]:
    """Where a `{name}>&-` closes the descriptor of a variable nothing set before it in a group or loop still open there, so
    that command fails. With groups that pair with nothing, a variable set anywhere on the line counts."""
    if not paired:
        names = {name for _, name in named}
        return [found.start() for found in _NAMED_CLOSE.finditer(skeleton) if found["var"] not in names]
    todo = sorted([(at, 0, what) for at, what, _ in events if not isinstance(what, int)] + [(at, 1, name) for at, name in named]
                  + [(found.start(), 2, found["var"]) for found in _NAMED_CLOSE.finditer(skeleton)], key=lambda item: item[:2])
    scopes: list[set[str]] = [set()]  # the variables set in each group open at this point
    found: list[int] = []
    for at, kind, what in todo:
        if kind == 0:
            if what in ("(", "{", "open"):
                scopes.append(set())
            elif len(scopes) > 1:
                scopes.pop()
        elif kind == 1:
            scopes[-1].add(what)
        elif not any(what in names for names in scopes):
            found.append(at)
    return found


_CLOSE_OR_MOVE = re.compile(r"(?<![\w&<>])(?:(\d+)[<>]&-|\d*[<>]&(\d+)-)")  # `3>&-` closes 3, `4>&3-` moves 3 to 4
_EXEC_COMMAND = re.compile(r"[ \t]*(?:[A-Za-z_]\w*=[^\s;&|()]*[ \t]+)*(?:eval[ \t]+[\"']?[ \t]*)?exec(?![^\s;&|()])")
_COMMAND_STARTS = re.compile(r"[;&|(`{\n]")


def _exec_shuts(text: str) -> list[tuple[int, int, bool]]:
    """Where an `exec` closes or moves a descriptor above 2, with the descriptor and whether it is a move."""
    if "&" not in text or "-" not in text or "exec" not in text:
        return []
    starts = [found.end() for found in _COMMAND_STARTS.finditer(text)]
    shuts = []
    for found in _CLOSE_OR_MOVE.finditer(text):
        k = bisect.bisect_right(starts, found.start())
        if int(found[1] or found[2]) > 2 and _EXEC_COMMAND.match(text, starts[k - 1] if k else 0):
            shuts.append((found.start(), int(found[1] or found[2]), bool(found[2])))
    return shuts


def _shut_fds(skeleton: str, raw: str, closes: dict[int, int], paired: bool, functions: bool) -> set[int]:
    """The descriptors above 2 that an `exec` may have shut where the reader doesn't follow it, by a close or a move: a move,
    a close in a function's body, which runs in the shell, and a close in a quoted string, as in `eval 'exec 3>&-'`."""
    text = raw if raw and len(raw) == len(skeleton) and "eval" in raw else skeleton
    shuts = _exec_shuts(text)
    if not shuts:
        return set()
    spans: list[list[int]] = []
    if functions and paired:
        for o, end in sorted(closes.items()):
            if skeleton[o] in "{(" and _BODY_OF.search(skeleton, max(0, o - 256), o):
                if spans and o < spans[-1][1]:
                    spans[-1][1] = max(spans[-1][1], end)
                else:
                    spans.append([o, end])
    shut: set[int] = set()
    for at, fd, move in shuts:
        j = bisect.bisect_right(spans, [at, float("inf")]) - 1
        if move or not paired or text is not skeleton and skeleton[at] != raw[at] or j >= 0 and at < spans[j][1]:
            shut.add(fd)
    return shut


def _closed_dups(skeleton: str, masked: str, raw: str = "", compounds: list | None = None) -> list[int]:
    """Where a simple command dups a descriptor above 2 that is not open when the shell gets to it, so that command fails:
    one not opened before it in the same command, by an `exec` before it, by a redirect on one of the 8 groups, `if`s
    or loops nearest around it, or by a call of the function it is in, as in `pytest >&3 3>f`, `pytest 3>&3` or
    `f() { pytest >&3; }; f 3>f`. Claude Code's shell starts with 0, 1 and 2 open.
    With a group that pairs with nothing, it reads none. `raw` is the text the skeleton came from: a quoted word
    after the `&` is no name."""
    events = sorted([(found.start(), found[0], found.end()) for found in re.finditer(r"[()]", skeleton)]
                    + [(at, brace, at + 1) for at, brace in _group_braces(skeleton)]
                    + [(found.start(1), "open", found.end(1)) for found in _OPENERS.finditer(skeleton)]
                    + [(found.start(1), "close", found.end(1)) for found in _CLOSERS.finditer(skeleton)]
                    + [(found.start(), int(found[2]), found.end()) for found in _FD_DUP_TO.finditer(skeleton)
                       if int(found[2]) > 2])
    if "case" in skeleton and ")" in skeleton and (patterns := _case_patterns(skeleton)[1]):
        events = [event for event in events if not (event[1] == ")" and event[0] in patterns)]  # a pattern's `)` closes nothing
    starts, by_fd, calls = [], {}, []  # calls: each call's name, span and the descriptors its redirects open
    functions = "()" in skeleton or "function" in skeleton
    closing = _NAMED_CLOSE.search(skeleton)
    named: list[tuple[int, str]] = []  # where the shell itself sets a variable a `{fd}` close may name
    for segment in re.finditer(r"[^;&|]+", masked):
        starts.append(segment.start())
        before, after = masked[max(0, segment.start() - 2):segment.start()], masked[segment.end():segment.end() + 2]
        alone = not (before.endswith("|") and not before.endswith("||") or after.startswith("|") and not after.startswith("||")
                     or after[:1] == "&" and after[:2] != "&&")  # an `exec` in a pipeline or behind `&` runs in a subshell
        called = functions and _COMMAND_WORD.match(skeleton, segment.start(), segment.end())
        if closing and alone:
            named += [(found.start(), found["name"]) for found in _NAMED_OPEN.finditer(skeleton, segment.start(), segment.end())]
            if _ASSIGNMENTS.fullmatch(skeleton, segment.start(), segment.end()):
                named += [(found.start(), found["name"]) for found in _NUMBER_ASSIGN.finditer(skeleton, segment.start(), segment.end())]
        fds: list[tuple[int, int]] = []
        for fd, at, sure in _openers(skeleton, segment.start(), segment.end()):
            if sure:
                by_fd.setdefault(fd, []).append(at)
            fds.append((fd, at))
        if called:  # a function's body runs with the redirects of the call, if they all work
            calls.append((called[1], segment.start(), segment.end(), fds))
    closes, stack, paired = {}, [], True  # each group's open, and the end of its close
    for at, what, end in events:
        if what in ("(", "{", "open"):
            stack.append(at)
        elif what in (")", "}", "close"):
            if not stack:
                paired = False
                break
            closes[stack.pop()] = end
    words = [found.start() for found in _WORD_DUP.finditer(skeleton)]
    if raw and len(raw) == len(skeleton):
        words = sorted(words + [found.start() for found in _NAME_DUP.finditer(skeleton)
                                if raw[found.start("name")] == skeleton[found.start("name")]])
    if closing:
        words = sorted(words + _unset_closes(skeleton, events, named, paired and not stack))
    if shut := _shut_fds(skeleton, raw, closes, paired and not stack, functions):
        words = sorted(words + [found.start() for found in _FD_DUP_TO.finditer(skeleton) if int(found[2]) in shut])
    if stack or not paired:  # a group that pairs with nothing, as a case pattern's `)`: open anywhere on the line counts
        opened = {int(found[1]) for found in _FD_OPENED.finditer(skeleton)}
        return sorted(words + [at for at, what, _ in events if isinstance(what, int) and what not in opened])
    runs: dict[int, set[int]] = {}

    def run(close_end: int) -> set[int]:
        """The descriptors the redirects after a group's close open."""
        if close_end not in runs:
            runs[close_end] = {fd for fd, _, sure in _openers(skeleton, close_end, _RUN_END.match(masked, close_end).end())
                               if sure}
        return runs[close_end]

    bodies: dict[int, str] = {}

    def called_with(group: int, fd: int, call_opens: dict[str, set[int]]) -> bool:
        """Is the group a function's body that a call opens the descriptor for?"""
        if group not in bodies:
            found = _BODY_OF.search(skeleton, max(0, group - 256), group)
            bodies[group] = found[1] or found[2] if found else ""
        return fd in call_opens.get(bodies[group], ())

    # the redirects after a function's body belong to its calls: the definition itself exits 0
    def_runs = [(end, _RUN_END.match(masked, end).end()) for o, end in closes.items()
                if functions and skeleton[o] in "{(" and _BODY_OF.search(skeleton, max(0, o - 256), o)]

    exec_open = _outer_opens(skeleton, masked, [(at, at) for at, what, _ in events if isinstance(what, int)]) if "exec" in skeleton else {}

    def_merged: list[list[int]] = []
    for start, stop in sorted(def_runs):
        if def_merged and start <= def_merged[-1][1]:
            def_merged[-1][1] = max(def_merged[-1][1], stop)
        else:
            def_merged.append([start, stop])

    def scan(call_opens: dict[str, set[int]]) -> list[int]:
        found: list[int] = []
        stack.clear()
        for at, what, end in events:
            if what in ("(", "{", "open"):
                stack.append(at)
            elif what in (")", "}", "close"):
                stack.pop()
            elif def_runs and (k := bisect.bisect_right(def_merged, [at, float("inf")]) - 1) >= 0 and at < def_merged[k][1]:
                continue
            else:
                segment_start = starts[bisect.bisect_right(starts, at) - 1] if starts else 0
                earlier = by_fd.get(what, [])
                k = bisect.bisect_left(earlier, at)
                if not (k and earlier[k - 1] >= segment_start or what in exec_open.get(at, ())
                        or any(what in run(closes[o]) for o in stack[-8:])
                        or call_opens and _innermost_called(stack[-8:], what, lambda o, fd: called_with(o, fd, call_opens), bodies)):
                    found.append(at)
        return found

    def opened_by_calls(failed: list[int]) -> dict[str, set[int]]:
        opens: dict[str, set[int]] = {}
        failed, gone = sorted(failed), set(failed)
        for name, start, end, fds in calls:
            k = bisect.bisect_left(failed, start)
            if not (k < len(failed) and failed[k] < end):
                opens.setdefault(name, set()).update(fd for fd, at in fds if at not in gone)
        if opens:  # a name defined twice, or unset, may reach another body
            defined = [found[1] or found[2] for found in _DEFINED_NAME.finditer(skeleton)]
            opens = {} if "unset" in skeleton or "unfunction" in skeleton else {
                name: fds for name, fds in opens.items() if defined.count(name) == 1}
        return opens

    bad = scan(opened_by_calls([]))
    if calls and bad:  # a call whose own redirect fails never runs the body
        bad = scan(opened_by_calls(bad))
    if compounds is not None and def_merged and raw and len(raw) == len(skeleton):  # a body whose redirect dups a descriptor nothing opens fails at every call
        where = [event[0] for event in events]
        looked = 0
        for o, end in closes.items():
            if skeleton[o] not in "{(":
                continue
            run_end = _RUN_END.match(masked, end).end()
            dups = [(at, fd) for at, fd, _ in events[bisect.bisect_left(where, end):bisect.bisect_left(where, run_end)] if isinstance(fd, int)]
            if not dups or looked >= 8 or not (body := _BODY_OF.search(skeleton, max(0, o - 256), o)):  # past 8 bodies it reads no more
                continue
            looked += 1
            name = re.escape(body[1] or body[2])
            at_calls = [found.start() for found in re.finditer(
                rf"(?<![^\s;&|({{`]){name}(?![^\s;&|)`<>]|[ \t]*\(\)|[ \t]*\{{)", raw) if not o - 256 <= found.start() < o]
            if at_calls and any(not any(
                    any(first < call for first in by_fd.get(fd, ())) or re.search(
                        rf"(?<![\w&<>]){fd}(?:<>|>>|>|<)(?!&-)", raw[call:call + len(_RUN_END.match(raw, call).group())])
                    for call in at_calls) for _, fd in dups):
                compounds.append((o, run_end))
    if compounds is not None and (bad or words):  # a group, `if` or loop whose own redirect fails is never entered
        failed = sorted(words + bad)
        for o, end in closes.items():
            run_end = _RUN_END.match(masked, end).end()
            k = bisect.bisect_left(failed, end)
            if k < len(failed) and failed[k] < run_end and not (
                    functions and skeleton[o] in "{(" and _BODY_OF.search(skeleton, max(0, o - 256), o)):
                compounds.append((o, run_end))
    return sorted(words + bad) if words else bad


def _inner_skips(line: str, spans: list[tuple[int, int]], depth: int, outer_open: bool = True) -> list[tuple[int, int]]:
    """`_skipped` inside each group and substitution on the line, down to `_NESTING` groups deep, as in
    `(false && pytest)`, with each span placed on the whole line. `outer_open` is whether something outside may open a
    descriptor above 2 for them; if not, a command inside that dups one nothing opens fails."""
    found: list[tuple[int, int]] = []
    for start, end in spans:
        inner = line[start:end]
        if not ("&&" in inner or "||" in inner) or not (_settles(inner) or _dups_above_2(inner)):
            continue
        nested: list[tuple[int, int]] = []
        inner_skeleton = _skeleton(inner, nested)
        if not inner_skeleton:
            continue
        masked = _masked(inner_skeleton)
        failing = []
        if not outer_open and _dups_above_2(inner_skeleton):
            failing = _closed_dups(inner_skeleton, _FD_REDIRECTS.sub(lambda match: "\x01" * len(match[0]), inner_skeleton), inner)
        inside = []
        if nested and _dups_above_2(inner):
            groups = [span for span in nested if inner[span[0] - 2:span[0]] != "=("]
            inside = sorted(_group_dups(inner, groups, depth + 1, outer_open or _opens_fd(inner_skeleton)))
        found += [(start + a, start + b) for a, b in _skipped(masked, [(a, b, inner[a:b]) for a, b in nested], inner, failing, inside)]
        if nested and depth < _NESTING:
            found += [(start + a, start + b) for a, b in _inner_skips(inner, nested, depth + 1, outer_open or _opens_fd(inner_skeleton))]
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


# A `setopt` that an `&&`, `then` or `do` follows.
_ONECMD_LIST = re.compile(r"(?<![^\s;&|(!{])setopt((?:[ \t]+[^\s;&|()<>]+)+)[ \t]*(?:&&|;[ \t]*(?:then|do)(?![^\s;&|()]))")


_SHELL_ENDERS = re.compile("exec|set|options|emulate|exit|logout|return|coproc")
_READONLY_NAME = re.compile(r"(?<![^\s;&|(`{])(?:readonly|(?:declare|typeset|local)(?:[ \t]+-\w+)*[ \t]+-\w*r\w*)(?:[ \t]+-\w+)*[ \t]+([A-Za-z_]\w*)")


def _assigned_readonly(line: str, spans: list[tuple[int, int]] = (), skeleton: str = "") -> bool:
    """Does the line set a name again after making it read-only, as in `readonly x=1; x=2`, which stops every shell? A
    name made read-only or set inside a subshell or a substitution, which `spans` hold, or in a stage that runs in a job of
    its own, ends only that."""
    merged: list[list[int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    def outside(at: int) -> bool:
        k = bisect.bisect_right(merged, [at, len(line) + 1]) - 1
        return not (k >= 0 and at < merged[k][1]) and not (skeleton and _alone_in_stage(skeleton, at))

    found = [mark for mark in _READONLY_NAME.finditer(line) if outside(mark.start())]
    if len(found) > 8:
        return True
    return any(outside(hit.start()) for mark in found for hit in re.compile(
        rf"(?<![\w.$-]){re.escape(mark[1])}(?:\+?=|\[)|(?<![^\s;&|(`{{])(?:export|declare|typeset|local|unset|read|for|readonly)[ \t]+(?:-\w+[ \t]+)*"
        rf"{re.escape(mark[1])}(?![\w])").finditer(line, mark.end()))


# An assignment to a name every shell, or both bashes, make read-only, which stops the shell.
_SHELL_READONLY = re.compile(r"(?:^|[;&|({`]|\b(?:then|do|else|elif|if|while|until)\b|!)[ \t]*(?:(?:export|declare|typeset|local)[ \t]+(?:[^\s;&|()]+[ \t]+)*?"
                             r"|(?:[A-Za-z_]\w*\+?=[^\s;&|()]*[ \t]+)*)(?P<name>UID|EUID|PPID|SHELLOPTS|BASHOPTS)\+?=")
_NEGATED_DEFINITION = re.compile(r"(?<![^\s;&|(`{])![ \t]+(?:function[ \t]+[^\s;&|()<>{}]+|[^\s;&|()<>{}=]+[ \t]*\(\))")
_ERREXIT = re.compile(r"(?<![^\s;&|{])(?:set[ \t]+(?:-[A-Za-z]*e[A-Za-z]*|-o[ \t]+errexit)|setopt[ \t]+errexit)(?![^\s;&|)])")
_BARE_FALSE = re.compile(r"(?:^|[;{\n])[ \t]*false[ \t]*(?:[;}]|$)")
_BRACE_IN_PARAMETER = re.compile(r"\$\{[^}$]*\{")
def _alone_in_stage(skeleton: str, at: int) -> bool:
    """Is the command at `at` followed by a `|` or a lone `&`, so that it runs in a job of its own and stops that job only?"""
    end = re.compile(r"[;&|]").search(skeleton, at)
    if not end:
        return False
    after = skeleton[end.start():end.start() + 2]
    return after[:1] == "|" and after != "||" or after[:1] == "&" and after != "&&"


_EVAL_SUBSCRIPT = re.compile(r"(?<![^\s;&|(`{])eval[ \t]+(?:[A-Za-z_]\w*\+?=[^\s;&|()]*[ \t]+)*[A-Za-z_]\w*\[[^\]\s]*\]\+?=")
# A declaration whose name is no identifier: it starts with a quote and holds a blank, or has a `-` in it.
_BAD_DECLARED = re.compile(r"""(?<![^\s;&|(`{])(?:export|readonly|declare|typeset)[ \t]+(?:-[A-Za-z]+[ \t]+)*"""
                           r"""(?:'[^'=]*[ \t.-][^'=]*'|"[^"=$]*[ \t.-][^"=$]*"|[A-Za-z_]\w*-[^\s;&|()<>=]*(?![^\s;&|()<>]))""")
# Dups bash fails and zsh runs, or the other way round: to a word (`2>&x1`, `2>&1x`), a closed descriptor to itself.
_SOFT_DUP = re.compile(_WORD_DUP.pattern + "|" + _NAME_DUP.pattern
                       + r"|(?<![\w&<>])(\d+)[<>]&0*(?P=self_fd)(?![\w-])".replace("(\\d+)", "(?P<self_fd>\\d+)", 1))
_SOFT_HINT = re.compile(r"[<>]&(?:[ \t]*(?:['\"\\\\]|0*(?:[A-Za-z_./]|\d+[^\s\d;&|()<>-]))|(?<=(\d)[<>]&)0*\1(?![\w-]))")  # cheap first look
_SHAPES_STATUS = re.compile(r"&&|\|\||!|exec|set|options|emulate|exit|logout|return|unset|unfunction|unhash|\(\)|function|eval|source|\.[ \t]")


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


_LAST_STAGE_END = re.compile(r"(?<![|&])\|&?[ \t]*(?:\{[ \t]*)?(?:exit|logout|return|exec)(?![^\s;&|)}])")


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
        if not _SHELL_ENDERS.search(inner) or "|" not in inner and "&" not in inner and "coproc" not in inner:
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


_SHAPES_BEFORE = re.compile(r"set|options|emulate|eval|source|\.[ \t]")  # what may make a failed dup end the shell
_OPENED_FD = re.compile(r"(?<![\w&<>])(\d+)[<>](?!&)")


def _soft_dup_matters(line: str) -> bool:
    """Does a dup one shell fails and another runs, as in `2>&x1` or `3>&3` of a closed descriptor, have an effect that the
    shells read differently: something after it reads its status or ends the shell, or `set -e` may stop the shell at it?"""
    first = last = None
    opened: dict[str, int] | None = None
    for soft in _SOFT_DUP.finditer(_call_text(line)):
        if soft["self_fd"]:
            if opened is None:
                opened = {}
                for found in _OPENED_FD.finditer(line):
                    opened.setdefault(found[1], found.start())
            if opened.get(soft["self_fd"], soft.start()) < soft.start():
                continue  # an earlier redirect opened it
        last = soft.start()
        if first is None:
            first = last
    if first is None:
        return False
    first = max(line.rfind(mark, 0, first) for mark in ";&|(`{\n") + 1  # the dup's own command may end the shell
    return bool(_SHAPES_STATUS.search(line, first) or _SHAPES_BEFORE.search(line, 0, last))


_ENDER_WORD = re.compile(r"(?<![\w.$-])(?:exec|set|setopt|options|emulate|exit|logout|return|coproc)(?![\w-])")
_OPENS_UNSEEN = re.compile(r"exec|eval|source|\.[ \t]|\(\)|function|coproc")  # what may open a descriptor the reader doesn't follow


def _may_end(line: str, skeleton: str, spans: list[tuple[int, int]]) -> bool:
    """Does a group, `if` or loop (not a subshell, which ends nothing outside it) that the reader thinks never runs hold a
    word that may end the shell, or a call of a function defined on the line, where something may open its descriptor
    that the reader doesn't see: an `exec`, `eval`, a function or a nest of 9 groups?"""
    if not (_OPENS_UNSEEN.search(line) or skeleton.count("{") + skeleton.count("(") > 8):
        return False
    defined = {found[1] or found[2] for found in _DEFINED_NAME.finditer(skeleton)} if "()" in skeleton or "function" in skeleton else set()
    marks = [found.start() for found in _ENDER_WORD.finditer(line)]
    if defined:
        marks = sorted(marks + [found.start() for found in _WORDS.finditer(line) if found[0] in defined])
    for start, end in spans:
        k = bisect.bisect_left(marks, start)
        if skeleton[start] != "(" and k < len(marks) and marks[k] < end:
            return True
    return False


_WORDS = re.compile(r"[^\s;&|(){}<>`$\"']+")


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
    sets: dict[str, int] = {}  # the variables an arithmetic expression assigns, with where
    if "((" in line and _ARITHMETIC.search(line):  # arithmetic runs no command: `x=$((pytest))` reads a variable
        for found in _ARITHMETIC.finditer(line):
            for named in _ARITHMETIC_SETS.finditer(found[2]):
                sets.setdefault(named["name"] or named["pre"] or named["post"], found.start(2))

        def blank(found: re.Match) -> str:
            if found[1] == "$" and _arith_error(found[2][2:-2]):
                broken.append(found.start())
            return found[1] + ("0" if found[1] == "$" else "x") * len(found[2])
        line = _ARITHMETIC.sub(blank, line)
        command = line + command[len(line):]
    if _QUOTED_AMP.search(line):
        line = _unquoted_dups(line)
        command = line + command[len(line):]
    if _SPACED_AMP.search(line):
        line = _closed_up(line)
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
    if "setopt" in line and any({word.lower().replace("_", "") for word in found[1].split()} & {"onecmd", "singlecommand"}
                                    for found in _ONECMD_LIST.finditer(line if spans else skeleton)):
        return None  # zsh runs nothing more of the list or the compound command, as in `setopt onecmd && pytest`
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
    if "set" in skeleton and "(" not in skeleton and (errexit := _ERREXIT.search(skeleton)) and (
            ending := _BARE_FALSE.search(skeleton, errexit.end())):
        late.append(ending.start())  # `set -e; false; pytest`: the `false` ends the shell
    if "!" in skeleton and "&&" in skeleton and (negated := _NEGATED_DEFINITION.search(skeleton)) and "&&" in skeleton[negated.end():]:
        late.append(negated.start())  # `! f() { :; } && pytest`: the definition exits 0, and the shells read its negation differently
    if ("readonly" in line or " -" in line and ("declare" in line or "typeset" in line or "local" in line)) and _assigned_readonly(line, spans, skeleton):
        return None  # a name made read-only and then set again: every shell stops there
    if ("UID" in skeleton or "PPID" in skeleton or "OPTS" in skeleton) and (readonly := _SHELL_READONLY.search(skeleton)):
        late.append(readonly.start("name"))  # `UID=1; pytest`: the assignment stops the shell
    if "${" in line and _BRACE_IN_PARAMETER.search(_call_text(line)):
        return None  # `echo ${x:-{a}; pytest`: zsh counts the inner `{` and refuses the line, bash ends the parameter at the first `}`
    for found in (_EVAL_SUBSCRIPT.search(skeleton) if "eval" in skeleton else None,
                  _BAD_DECLARED.search(line) if "export" in line or "readonly" in line or "declare" in line or "typeset" in line else None):
        if found and not _alone_in_stage(skeleton, found.start()):
            late.append(found.start())  # zsh stops at `eval a[1]=1 true` (a pattern that matches nothing) and at `export 'a b'`
    if ("<&" in line or ">&" in line) and _SOFT_HINT.search(line) and _soft_dup_matters(line):
        return None  # a dup one shell fails and another runs, as in `2>&x1` or `3>&3`, where what follows reads its status or ends the shell
    if late:  # zsh stops at the pipeline whose backticks it can't parse, and bash runs nothing after it we can read
        cut = max((found.end() for found in re.finditer(r"&&|\|\||;|(?<![<>|&])&(?![&>])", skeleton[:min(late)])), default=0)
        command = line = line[:cut] + " " * (len(line) - cut)
        skeleton = skeleton[:cut] + " " * (len(skeleton) - cut)
        spans = [span for span in spans if span[1] <= cut]
    bad = []
    chain = "&&" in skeleton or "||" in skeleton
    constant = chain and (_settles(skeleton) or skeleton != line and _settles(line))
    subs = [(start, end, line[start:end]) for start, end in (*spans, *arrays)] if chain else []
    live = skeleton  # an `exec 3>f` a `false &&` skips opens nothing
    never: list[tuple[int, int]] = []  # the groups, `if`s and loops a failed redirect of their own keeps from running
    if constant and ("exec" in skeleton or "()" in skeleton or "function" in skeleton):
        blanked = list(skeleton)
        for start, end in _skipped(_masked(skeleton), subs, line):
            blanked[start:end] = ":" + " " * (end - start - 1)
        live = "".join(blanked)
    if _dups_above_2(skeleton):
        bad = _closed_dups(live, _FD_REDIRECTS.sub(lambda found: "\x01" * len(found[0]), live), line, never)
        if never and _may_end(line, skeleton, never):
            return None  # the reader may have missed what opens the descriptor, and then the group runs and ends the shell
    inner = spans and ("&&" in line or "||" in line) and (_settles(line) or _dups_above_2(line)) and _inner_skips(line, spans, 1, _opens_fd(skeleton))
    if spans and "|" in line and _ends_word(line) and _LAST_STAGE_END.search(line):
        inner = [*(inner or []), *_exits_stage(line, spans, 1)]
    groups = [span for span in (*spans, *arrays) if line[span[0] - 2:span[0]] != "=("]  # the subshells the line holds
    failing = _group_dups(line, groups, 1, _opens_fd(skeleton),
                          _outer_opens(live, _masked(live), groups)) if groups and _dups_above_2(line) else []
    ends = (_SHELL_ENDERS.search(skeleton)  # what may end a shell
            and any(mark in skeleton for mark in ("|", "&", "()", "coproc"))  # where a subshell may hold it
            or "()" in skeleton or "function" in skeleton)  # or a function's body
    held = not ends and bool(groups) and ("()" in line or "function" in line)  # a function defined in a subshell
    held_wraps = _group_wraps(line, groups, 1) if groups and ("|" in line or "&" in line or "coproc" in line) and _SHELL_ENDERS.search(line) else []
    if not bad and not constant and not ends and not inner and not held and not failing and not never and not held_wraps:
        return command
    masked = _masked(skeleton)
    out, n = list(command), 0
    skipped = _skipped(masked, subs, line, bad, sorted(failing)) if constant or (bad or failing) and chain else []
    if skipped:
        blanked = list(masked)
        for start, end in skipped:
            out[start:end] = blanked[start:end] = ":" + " " * (end - start - 1)
        masked = "".join(blanked)
    for start, end in (*(inner or []), *failing, *never):
        out[start:end] = ":" + " " * (end - start - 1)
    for segment in re.finditer(r"[^;&|]+", masked):
        while n < len(bad) and bad[n] < segment.start():
            n += 1
        if n < len(bad) and bad[n] < segment.end():
            out[segment.start():segment.end()] = ":" + " " * (segment.end() - segment.start() - 1)
    wrap, idle, cuts, alone, split = (_subshells(masked, "".join(out), groups, sets) or ([], [], [], [], False)) if ends else ([], [], [], [], False)
    if groups and ("()" in line or "function" in line):
        for found in _group_functions(line, groups, 1):
            if found[0] == 3:
                split = True
            else:
                (idle, cuts, alone)[found[0]].append(found[1:])
    if split:
        return None  # a call that runs a body in one shell only, after bash's plain `unset f` or a definition in a last stage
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


def _opens_fd(skeleton: str) -> frozenset[int | str]:
    """The descriptors something in this text opens for the groups in it: those a redirect names, and the variables a
    `{fd}` redirect sets. A `{fd}` redirect opens one of 10 or above that nobody can name, so no literal dup counts."""
    opened: set[int | str] = {int(found[1]) for found in _FD_OPENED.finditer(skeleton)}
    if "{" in skeleton and re.search(r"\{\w+\}[<>]", skeleton):
        opened.update(found["name"] for found in _NAMED_OPEN.finditer(skeleton))
    return frozenset(opened)


def _outer_opens(skeleton: str, masked: str, groups: list[tuple[int, int]]) -> dict[int, frozenset]:
    """For each subshell's start, the descriptors open when it runs: those an `exec` before it opened for the shell and no
    later `exec` closed, and those a redirect on it or on a group around it opens. An `exec` in a subshell, a pipeline, a
    backgrounded command or a function's body leaves the shell as it was."""
    items: list[tuple[int, int, object]] = []  # position, order, what
    patterns = _case_patterns(skeleton)[1] if "case" in skeleton and ")" in skeleton else ()  # a case pattern's `)` closes no group
    for found in re.finditer(r"[()]", skeleton):
        if found.start() not in patterns:
            items.append((found.start(), 0, found[0]))
    for at, brace in _group_braces(skeleton):
        items.append((at, 0, brace))
    for found in _OPENERS.finditer(skeleton):
        items.append((found.start(1), 0, "open"))
    for found in _CLOSERS.finditer(skeleton):
        items.append((found.start(1), 0, "close"))
    functions = "()" in skeleton or "function" in skeleton
    for segment in re.finditer(r"[^;&|]+", masked):
        before, after = masked[max(0, segment.start() - 2):segment.start()], masked[segment.end():segment.end() + 2]
        alone = not (before.endswith("|") and not before.endswith("||") or after.startswith("|") and not after.startswith("||")
                     or after[:1] == "&" and after[:2] != "&&")
        if alone and functions and (called := _COMMAND_WORD.match(skeleton, segment.start(), segment.end())):
            items.append((segment.start(), 1, ("call", called[1])))
        if alone and re.match(r"[\s({]*(?:(?:[^\s;&|()<>{}]+[ \t]*\(\)|function[ \t]+[^\s;&|()<>{}]+(?:[ \t]*\(\))?)[ \t]*\{[\s{]*)?(?:(?:then|do|else)[ \t]+)?exec(?![^\s;&|()])", skeleton[segment.start():segment.end()]):
            for fd, at, sure in _openers(skeleton, segment.start(), segment.end()):
                if sure:
                    items.append((at, 1, (fd, True)))
            for found in re.finditer(r"(?<![\w&<>])(\d+)[<>]&-", skeleton[segment.start():segment.end()]):
                items.append((segment.start() + found.start(), 1, (int(found[1]), False)))
    for start, _ in groups:
        items.append((start, 2, start))
    items.sort(key=lambda item: item[:2])
    opened: set[int] = set()
    body_opens: dict[str, set[int]] = {}  # the descriptors the `exec`s in each function's body open
    stack: list[tuple[int, frozenset, frozenset]] = []  # each open group's end, what the shell had open, what its redirects and those around it open
    starts = {}
    ends: dict[int, int] = {}
    pending: list[int] = []
    for at, _, what in items:
        if not isinstance(what, str):
            continue
        if what in ("(", "{", "open"):
            pending.append(at)
        elif what in (")", "}", "close"):
            if not pending:
                return {}
            ends[pending.pop()] = found_end = at + 1
    pending.clear()
    changes, shot = 0, (-1, frozenset())  # how often `opened` changed, and its last copy by that count

    def snapshot() -> frozenset:
        nonlocal shot
        if shot[0] != changes:
            shot = (changes, frozenset(opened))
        return shot[1]

    def joined(first: frozenset, second: frozenset) -> frozenset:
        return first | second if first and second else first or second

    in_body, body_marks = 0, []  # how many of the groups open around this point are function bodies, where a call may open anything

    for at, _, what in items:
        if isinstance(what, int):
            if what not in starts and not in_body:
                starts[what] = joined(snapshot(), stack[-1][2] if stack else frozenset())
        elif isinstance(what, tuple):
            if what[0] == "call":  # a call of a function whose body ran an `exec` leaves what it opened
                opened.update(body_opens.get(what[1], ()))
                changes += 1
                continue
            fd, opens = what
            (opened.add if opens else opened.discard)(fd)
            if opens and pending and skeleton[pending[-1]] == "{" and (body := _BODY_OF.search(skeleton, max(0, pending[-1] - 256), pending[-1])):
                body_opens.setdefault(body[1] or body[2], set()).add(fd)
            changes += 1
        elif what in ("(", "{", "open"):
            end = ends.get(at, at + 1)
            own = frozenset()
            if end <= len(masked) and not (what == "(" and skeleton[max(0, at - 1)] in "$<>"):
                own = frozenset(fd for fd, _, sure in _openers(skeleton, end, _RUN_END.match(masked, end).end()) if sure)
            around = joined(stack[-1][2] if stack else frozenset(), own)
            if what == "(" and at + 1 not in starts and not in_body:
                starts[at + 1] = joined(snapshot(), around)
            stack.append((end, snapshot(), around))
            pending.append(at)
            body_marks.append(what != "open" and bool(_BODY_OF.search(skeleton, max(0, at - 256), at)))
            in_body += body_marks[-1]
        elif what in (")", "}", "close") and stack:
            end, before, own = stack.pop()
            at_open = pending.pop() if pending else 0
            in_body -= body_marks.pop()
            tail = masked[end:end + 3].lstrip()
            head = masked[:at_open].rstrip()
            if skeleton[at_open] == "(" or tail.startswith("|") and not tail.startswith("||") or (
                    tail.startswith("&") and not tail.startswith("&&")) or head.endswith("|") and not head.endswith("||") or (
                    skeleton[at_open] != "(" and _BODY_OF.search(skeleton, max(0, at_open - 256), at_open)):
                if shot[0] != changes or shot[1] is not before:  # what its `exec`s opened or closed stays in the group
                    opened = set(before)
                    changes += 1
                    shot = (changes, before)
    return starts


def _group_dups(line: str, groups: list[tuple[int, int]], depth: int, outer_open: frozenset[int | str],
                outer_at: dict[int, frozenset] | None = None, named: frozenset | None = None) -> list[tuple[int, int]]:
    """The simple commands inside the groups and substitutions of the line that dup a descriptor above 2 nothing opened,
    as in `(pytest >&3)`: each fails. A descriptor a redirect or `exec` opens anywhere outside its groups counts as open
    in them, down to `_NESTING` groups deep, with each span placed on the whole line."""
    found: list[tuple[int, int]] = []
    if named is None:
        named = frozenset(name for name in outer_open if isinstance(name, str))
    for start, end in groups:
        inner = line[start:end]
        if not _dups_above_2(inner):
            continue
        nested: list[tuple[int, int]] = []
        skeleton = _skeleton(inner, nested)
        if not skeleton:
            continue
        masked = re.sub(r"[<>]&", "\x01\x01", _FD_REDIRECTS.sub(lambda match: "\x01" * len(match[0]), skeleton))
        bad, n = _closed_dups(skeleton, _FD_REDIRECTS.sub(lambda match: "\x01" * len(match[0]), skeleton), inner), 0
        opened = outer_open if outer_at is None or start not in outer_at or _BODY_OF.search(line, max(0, start - 257), start - 1) else (
            outer_at.get(start, frozenset()) | named if named else outer_at.get(start, frozenset()))  # a call opens a body's
        if opened:
            shut = {fd for _, fd, _ in _exec_shuts(skeleton)}
            bad = [at for at in bad if not ((dup := _FD_DUP_TO.match(skeleton, at))
                                            and int(dup[2]) in opened and int(dup[2]) not in shut)
                   and not ((close := _NAMED_CLOSE.match(skeleton, at)) and close["var"] in opened)]
        for segment in re.finditer(r"[^;&|]+", masked):
            while n < len(bad) and bad[n] < segment.start():
                n += 1
            if n < len(bad) and bad[n] < segment.end():
                found.append((start + segment.start(), start + segment.end()))
        nested = [span for span in nested if inner[span[0] - 2:span[0]] != "=("]
        if nested and depth < _NESTING:
            here = _opens_fd(skeleton)
            found += [(start + a, start + b) for a, b in _group_dups(
                inner, nested, depth + 1, opened | here if here else opened, None, named | {name for name in here if isinstance(name, str)} if here else named)]
    return found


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
_RARE_WORDS = re.compile(
    r"(?<![\w$.-])(?:trap|readonly|local|coproc|setopt|unsetopt|emulate|zmodload|autoload|errexit)(?![\w.-])"
    r"|(?<![\w$])options\[|(?<![\w${])(?:UID|EUID|PPID|BASHOPTS|SHELLOPTS)(?!\w)"
    r"|(?<![\w$.-])(?:[3-9]|[1-9]\d+)[<>]|[<>]\s*&\s*(?:\d+-|\d\d|[3-9]|-|\$)|\{[A-Za-z_]\w*\}\s*[<>]"
    r"|[$`]\(?\s*(?:!|exit(?![\w-]))|!\s+!|\$'[^']*\\")
_REMOVERS = re.compile(r"(?<![\w$.-])(?:unset|unfunction|unhash|disable)(?![\w.-])")
_SET_FLAGS = re.compile(r"(?<![\w$.-])set\s+(?:[-+]\w*\s+)*[-+][A-Za-z]*[eno]")
_SEGMENTS = re.compile(r"[;|\n(){}`]|&&|(?<![<>])&(?!>)")
_ENV_ARG = re.compile(r"-i|\w+=.*")
_PREFIXES = frozenset(("sudo", "nohup", "command", "builtin", "env", "time", "nice", "xargs", "eval", "!", "then", "do", "else", "if",
                       "while", "until", "sh", "bash", "zsh", "dash", "ksh"))


def _rare(command: str) -> bool:
    """Whether the command uses a construct the reader does not model, with its quotes and backslashes taken out:
    the shells differ on these, or fail on them in ways that depend on state the reader does not follow."""
    text = command.translate(_NO_QUOTES)
    if _RARE_WORDS.search(text) or _REMOVERS.search(text) and _DEFINES.search(text) or _SET_FLAGS.search(text):
        return True
    for segment in _SEGMENTS.split(text):
        lead = True  # only prefixes of a command come before the word
        declared = False
        words = segment.split()
        for k, word in enumerate(words):
            name = word.rsplit("/", 1)[-1]
            after = words[k + 1] if k + 1 < len(words) else ""
            if lead and name in ("declare", "typeset", "export") and not declared:
                declared = True
                if any(item[:1] in "-+" and item[1:2].isalpha() for item in words[k + 1:]):
                    return True
            elif lead and name == "exec" and ("<" in segment or ">" in segment):
                return True
            elif name in ("time", "nice") and after[:1] == "-" or name == "command" and after[:1] == "-" and after not in ("-v", "-V"):
                return True
            elif name in ("timeout", "gtimeout") and after and not after.isdecimal():
                return True
            elif name == "env":
                j = k + 1
                while j < len(words) and (_ENV_ARG.fullmatch(words[j]) or words[j] == "-u" and j + 1 < len(words)):
                    j += 2 if words[j] == "-u" else 1
                if j < len(words) and words[j][:1] == "-":
                    return True
            lead = lead and (word[:1] == "-" or name in _PREFIXES or bool(_ENV_ARG.fullmatch(word)))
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
    if "eval" in kept and "--" in kept:
        kept = _EVAL_DASHES.sub(lambda found: found[1] + "eval   ", kept)  # `eval -- x` is `eval x`, whatever reads `eval` next
    if posix and not depth and _rare(kept):
        return False
    if posix and (kept := _unrefused(kept)) is None:
        return False
    # The pipe that ends a heredoc's line takes the command after the heredoc, not the code the heredoc stands for.
    if "|" in kept and _EMPTY_PIPE.search(_bare(kept.replace(f"python -c '{_CHECKED}'", ""))):
        return False
    # zsh's options array: pairs that turn running off, or an assigned plain value, which zsh fails on
    if posix and "options" in kept and (any(map(_options_array_stops, _OPTIONS_ARRAY.finditer(kept)))
                                        or _assigns_options(kept)):
        return False
    if posix and "trap" in kept and "kill" not in kept:  # `trap pytest EXIT` runs the action at the end
        for found in itertools.islice(_TRAP_ACTION.finditer(kept), 16):
            action = next(group for group in found.group("single", "double", "plain") if group is not None)
            if action.strip() and _trap_fires(found["signals"].split(), kept, found.end()) and not _trap_set_in_pipe(
                    kept, found.start(), found.end()) and not _trap_undone(kept, found.end(), found["signals"].split()
                                                                           ) and is_check(action, rewrite, depth + 1):
                return True
    tags, closes = ([], {}) if posix else (None, None)  # a rewrite keeps one list of words per simple command
    parts = _parts(kept, True, tags=tags, closes=closes)
    skip_to, later = 0, []  # read nothing before `skip_to`, and from each `later` start on, nothing before its end
    for n, words in enumerate(rewrite(parts) if rewrite else parts):
        if n % 1024 == 1023 and not _charge(0):  # a long command read past the hook run's budget: the rest is no check
            return False
        while later and later[0][0] <= n:
            skip_to = max(skip_to, heapq.heappop(later)[1])
        if n < skip_to:
            continue  # a `set -n` or an `exec` before it ended the subshell it is in
        shell, opened = tags[n] if tags else (0, 0)
        if posix and _stops(words, depth):
            if not shell:
                return False  # the shell reads what follows and runs none of it
            skip_to = closes.get(shell, len(parts))
            continue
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


_WORD_RUN = re.compile(r"[^\\'\" \t\r<>;&|()`\n]+")
_QUOTED_RUN = re.compile(r'[^"\\]*')


_QUOTED_SUBSTITUTION = re.compile(r"\$\((?!\()|`")
_BACKTICK_END = re.compile(r"(?:[^\\`]|\\.)*`?", re.S)


_SHELL_IDS = itertools.count(1)
# A duration both GNU and macOS `timeout` take: a decimal or hex number, then one lowercase unit.
_DURATION = re.compile(r"(\+?(?:(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?|0[xX](?:[0-9a-fA-F]+\.?[0-9a-fA-F]*|\.[0-9a-fA-F]+)(?:[pP][+-]?\d+)?))([smhd]?)")
_INFINITE = re.compile(r"\+?(?i:inf(?:inity)?)[smhd]?")


def _duration(word: str, gnu: bool, after: bool = False) -> bool:
    """Is this a duration `timeout` takes? macOS refuses 100,000,001 seconds or more and `inf`, which GNU `gtimeout` takes.
    The time after `-k` may carry a sign and has no limit when it has no unit."""
    word = word.lstrip(" \t\n\v\f\r")  # both skip leading white space
    found = _DURATION.fullmatch(word[1:] if after and word[:1] == "-" else word)
    if not found:
        return gnu and bool(_INFINITE.fullmatch(word))
    try:
        number = float.fromhex(found[1]) if "x" in found[1].lower() else float(found[1])
    except OverflowError:
        return gnu or after
    return gnu or number * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[found[2]] < 100_000_001 or after and not found[2]


_FD_NUMBER = re.compile(r"[0-9]+")


def _quoted_word(word: str, escaped: int | None, before: list[str]) -> str:
    """A word as the shell reads it once quoted, in command position: `'time'` is the program, as `\\time` is, and a word with
    a quote or a backslash before its `=` names a command, as in `\\time=1`, and is no assignment."""
    if escaped is None or before and not (before[0] in _KEYWORD_WORDS or _ASSIGN.match(before[0])) or not all(
            w in _KEYWORD_WORDS or _ASSIGN.match(w) for w in before):
        return word
    if word == "time":
        return "/usr/bin/time"
    return "./" + word if 0 <= escaped <= word.find("=") and _ASSIGN.match(word) else word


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
    escaped: int | None = None  # where the first quote or backslash of this word stands in it
    has_brace = "${" in command
    brace = 0  # the `${` this word holds that no `}` closes: its spaces and `#` are no break and no comment
    while i < len(command):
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
                    words.append(word if escaped is None else _quoted_word(word, escaped, words))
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
                    words = []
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
        words.append(word if escaped is None else _quoted_word(word, escaped, words))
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
_ARRAY_SUBSTITUTION = re.compile(r"'[^']*'?|\\.|(?<![^\s(])#[^\n]*|(?P<at>\$\((?!\()|`)", re.S)


def _substitution_end(command: str, at: int) -> int:
    """Where the `$(...)` or backtick substitution that starts at `at` ends."""
    return _array_end(command, at + 1) if command[at] == "$" else _BACKTICK_END.match(command, at + 1).end()


def _substitution_parts(command: str, at: int, end: int, nest: int, tags: list | None, closes: dict | None) -> list[list[str]]:
    """The simple commands inside the substitution at `command[at:end]`, tagged in `tags` as in a subshell of its own."""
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


# The flags of the wrappers whose own options are known: the letters that are switches, the letters and long flags that
# take a value, and whether a bare `-` or a number as a flag is a switch. `mac` holds the flags macOS takes; the rest are GNU's,
# which macOS refuses. A flag in neither is read as any other.
_OWN_FLAGS = {
    "env": {"switches": "iv0", "values": "uCPSa", "bare": True,
            "long": {"--ignore-environment": 0, "--null": 0, "--debug": 0, "--unset": 1, "--chdir": 1, "--split-string": 1,
                     "--argv0": 1, "--block-signal": 0, "--default-signal": 0, "--ignore-signal": 0,
                     "--list-signal-handling": 0},
            "mac": {"switches": "iv", "values": "uPSC", "bare": True}},
    "nice": {"switches": "0123456789", "values": "n", "numbers": True, "long": {"--adjustment": 1},
             "mac": {"switches": "0123456789", "values": "n", "numbers": True}},
    "command": {"switches": "p", "values": "", "mac": {"switches": "p", "values": ""}},
}


def _flag_issue(flags: list[str], full: dict, mac: dict, key: str = "") -> str:
    """"bad" when one of these flags of a wrapper is no flag of its, "path" when one sets the search path the check is found
    on (`env -i`, `env -`, `env -P dir`, `command -p`), "gnu" when one is GNU's alone, which macOS refuses, else ""."""
    issue, k = "", 0
    while k < len(flags):
        word, k = flags[k], k + 1
        if word == "--":
            break
        if not (word[:1] == "-" and len(word) > 1 or word == "-"):
            continue
        if key == "env" and (word == "-" or word[:2] != "--" and next((c for c in word[1:] if c in "iuSCP"), "") in ("i", "P")):
            if not any(item.startswith("PATH=") for item in flags):  # `env -i PATH=$PATH pytest` names its own path
                return "path"
        if key == "command" and word[:2] != "--" and "p" in word[1:]:
            return "path"
        known = _own_flag(word, mac)
        if known is None:
            known = _own_flag(word, full)
            if known is None:
                return "bad"
            issue = "gnu"
        k += known
    return issue

def _own_flag(word: str, own: dict) -> int | None:
    """1 when this flag of a wrapper in `_OWN_FLAGS` takes the word after it, 0 when it is a switch or carries its value,
    None for one the wrapper doesn't list. A cluster such as `-iu` ends at the first letter that takes a value, and a long
    flag stands for the one it abbreviates."""
    if word == "-":
        return 0 if own.get("bare") else None
    if word.startswith("--"):
        name, equals, _ = word.partition("=")
        if own.get("numbers") and name[2:].isdigit():
            return 0
        long = own.get("long", {})
        named = [flag for flag in long if flag.startswith(name)] if len(name) > 2 else []
        flag = name if name in long else named[0] if len(named) == 1 else None
        return None if flag is None else int(bool(long[flag]) and not equals)
    for n, letter in enumerate(word[1:], 2):
        if letter in own["values"]:
            return int(n == len(word))
        if letter not in own["switches"]:
            return None
    return 0


def _find(words: list[str], i: int, positionals: int, wanted, values: set | None = None, assigns=_ASSIGN,
          own: dict | None = None) -> int:
    """The index of the next command word from `i`, past assignments that match `assigns` when given, `positionals`
    other words and flags with the value each takes: the next word unless it is `wanted`, or, when `values` is given,
    only for a flag in it. For a wrapper with `own` flags, those are read as the wrapper reads them and end at the first
    word that is no flag."""
    flags = True
    while i < len(words):
        word = words[i]
        if flags and word == "--":
            flags, i = False, i + 1
        elif flags and (word.startswith(("-", "+")) and len(word) > 1 or own and own.get("bare") and word == "-"):
            i += 1
            known = _own_flag(word, own) if own and word[0] == "-" else None
            if known is not None:
                i += known if i < len(words) else 0
            elif "=" not in word and i < len(words) and (word in values if values is not None else (
                    not words[i].startswith(("-", "+")) and not wanted(words[i]))):
                i += 1
        elif assigns and assigns.match(word):
            i += 1
            flags = flags and not own
        elif positionals and not wanted(word):
            positionals, i = positionals - 1, i + 1
        else:
            return i
    return i


_TIMEOUT_LONG = {"--foreground": 0, "--preserve-status": 0, "--verbose": 0, "--kill-after": 1, "--signal": 1}
_SIGNAL_NAMES = frozenset("HUP INT QUIT ILL TRAP ABRT EMT FPE KILL BUS SEGV SYS PIPE ALRM TERM URG STOP TSTP CONT CHLD "
                          "TTIN TTOU IO XCPU XFSZ VTALRM PROF WINCH INFO USR1 USR2".split())  # macOS's
_GNU_SIGNAL_NAMES = _SIGNAL_NAMES | frozenset("IOT CLD POLL PWR STKFLT".split())


def _signal(word: str, gnu: bool) -> bool:
    """Is this a signal `timeout -s` takes: a name, with or without `SIG` and in any case, or a number from 1 up?"""
    if word.isdigit():
        return 1 <= int(word) <= (64 if gnu else 31)
    name = word.upper()
    return (name[3:] if name.startswith("SIG") else name) in (_GNU_SIGNAL_NAMES if gnu else _SIGNAL_NAMES)


def _after_duration(words: list[str], i: int, gnu: bool) -> int | None:
    """The index of the command a `timeout` at `words[i]` runs, past its flags and its duration; None when a flag is one it
    doesn't take, the word where the duration goes is none, or a `-k` or `-s` value is none. A flag's value is no
    duration, as in `timeout -k 5 pytest`."""
    k = i + 1
    letters = "fkpsv"  # GNU 9 takes `-f` and `-p` too
    while k < len(words) and words[k].startswith("-") and len(words[k]) > 1:
        flag, k = words[k], k + 1
        if flag == "--":
            break
        value, kind = None, ""
        if flag.startswith("--"):
            name, equals, given = flag.partition("=")
            named = [name] if name in _TIMEOUT_LONG else [long for long in _TIMEOUT_LONG if long.startswith(name)]
            if len(named) != 1:
                return None  # a flag it doesn't take, or `--help`, which runs nothing
            kind = named[0][2]  # `k`, `s`, `f`, `p` or `v`
            if _TIMEOUT_LONG[named[0]]:
                value = given if equals else (words[k] if k < len(words) else "")
                k += not equals
            elif equals:
                return None
        else:
            for n, letter in enumerate(flag[1:], 2):
                if letter not in letters:
                    return None
                if letter in "ks":
                    kind, value = letter, flag[n:]
                    if not value:
                        value, k = words[k] if k < len(words) else "", k + 1
                    break
        if value is not None and ("$" in value or not (
                _duration(value, gnu, True) if kind == "k" else _signal(value, gnu) if kind == "s" else True)):
            return None  # the kill-after time is a duration and the signal a signal, and a variable may hold neither
    if k >= len(words) or "$" in words[k] or not _duration(words[k], gnu):
        return None  # a variable may be empty, and then `timeout` takes the command as its duration
    return k + 1


def _bad_increment(flags: list[str]) -> bool:
    """Does a `nice` given these words get an increment that is no whole number: `-n false`, `--adjustment=x`?"""
    for n, word in enumerate(flags):
        if word == "-n" or word == "--adjustment":
            value = flags[n + 1] if n + 1 < len(flags) else ""
        elif word.startswith("--adjustment=") or word.startswith("-n") and len(word) > 2 and not word.startswith("--"):
            value = word.partition("=")[2] if word.startswith("--") else word[2:]
        else:
            continue
        if "$" not in value and not re.fullmatch(r"[-+]?\d+", value):
            return True
    return False


def _unwrap(words: list[str], i: int, crossed: list | None = None) -> int:
    """The index of the command that runs once the wrappers from `i` are past. Into `crossed` goes the name of each wrapper
    past, then False after a `timeout` that can't run its command, or None for one it can't tell."""
    crossed = [] if crossed is None else crossed
    shell = not (i and _ASSIGN.match(words[i - 1]))  # `time` is the shell's own only where a keyword can be, not after `x=1`
    assigned = False  # whether the wrapper before is `eval` with assignments, as in `eval x=1 time pytest`
    while i < len(words):
        name, rest = _base(words[i]), words[i + 1:i + 3]
        key = next((k for k in (" ".join([name, *rest]), " ".join([name, *rest[:1]]), name) if k in _WRAPPERS), None)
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
        if key == "!" and (not shell or any(name not in _SHELL_ASSIGNS and name != "coproc" for name in crossed if name)):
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
        command = _find(words, i + key.count(" ") + 1, _WRAPPERS[key], _known, _VALUE_FLAGS.get(key), assigns, _OWN_FLAGS.get(key))
        shell = own and not any(_ASSIGN.match(word) for word in words[i + 1:command])  # `eval x=1 time`
        assigned = key == "eval" and own and not shell
        if key == "env" and command < len(words) and not {"-0", "--null"}.isdisjoint(words[i + 1:command]):
            crossed += [key, False]
            return len(words)  # `env -0 true`: every `env` refuses a command with `-0`
        if key in _OWN_FLAGS and (issue := _flag_issue(words[i + 1:command], _OWN_FLAGS[key], _OWN_FLAGS[key]["mac"], key)) and not (
                issue == "path" and words[command:command + 1] in (["true"], ["false"])):  # the system path has those two
            crossed += [key, False if issue == "bad" else None if issue == "path" else _SPLIT]
            return len(words)  # a flag the wrapper doesn't take, or one only GNU's takes: nothing runs on macOS
        if key == "nice" and _bad_increment(words[i + 1:command]):
            crossed += [key, False]
            return len(words)  # `nice -n false pytest`: no increment it can read, so nothing runs
        if key in ("timeout", "gtimeout"):
            command = _after_duration(words, i, key == "gtimeout")
            if command is None:
                crossed += [key, False]
                return len(words)  # `timeout pytest`, `timeout -k 5 pytest`: no duration it can read, so nothing runs
        if any(w in _LINE_FLAGS.get(key, ()) for w in words[i + 1:command]):
            return i
        crossed.append(key)
        i = command
    return i


def _runs_check(words: list[str], i: int, rewrite=None, depth: int = 0) -> bool:
    """Does the command at `words[i]` run a check?"""
    while (i := _unwrap(words, i)) < len(words):
        word = words[i]
        name = _base(word)
        pair = " ".join([name, *words[i + 1:i + 2]])
        python = bool(_PYTHON.fullmatch(name) or _VARIABLE.fullmatch(word)) or pair == "coverage run"
        if name in _LINE_FLAGS:
            k = next((k for k in range(i + 1, len(words)) if words[k] in _LINE_FLAGS[name]), len(words))
            return k + 1 < len(words) and is_check(words[k + 1], rewrite, depth + 1)
        if name in _WINDOWS_SHELLS:
            k = (1 + next((n for n in range(i + 1, len(words)) if words[n].lower() in ("/c", "/k", "/r")), len(words))
                 if name == "cmd" else _powershell_line(words, i + 1))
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
            if _TASK.fullmatch(words[i]) or words[i] == "t":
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
            return k < len(words) and bool(_TASK.fullmatch(words[k]))
        if name in _TASK_ANY:
            # make's dry run, question, touch and version modes, alone or in a cluster before a flag that takes a value
            if name.endswith("make") and any(re.match(r"-[^-CfIoOEWjlnqt]*[nqtv]", w) or w in ("--question", "--touch")
                                             for w in rest):
                return False
            values = _VALUE_FLAGS.get(name, ())
            # A task may carry its project, as in `gradle :app:test` or `nx run web:lint`. Gradle's build task runs
            # its check task; any other bare build only compiles.
            return any(_TASK.fullmatch(w) or _TASK.fullmatch(task := w.rsplit(":", 1)[-1])
                       or (task == "build" and name.startswith("gradle"))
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
    named = _SCRIPT.fullmatch(script) or (script.endswith(".sh") and any(
        _SCRIPT.fullmatch(re.split(r"[:\[]", w, maxsplit=1)[0]) for w in args))
    return bool(named) and not _prints(args)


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
            if module == "dbm.dumb" and len(node.args) < 2 and not node.keywords:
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


def _powershell_line(words: list[str], k: int) -> int:
    """The index where the command text of `pwsh` or `powershell` starts, or the end when it runs a file or nothing."""
    while k < len(words) and words[k].startswith("-"):
        flag = words[k][1:].lower()
        if flag and "command".startswith(flag):
            return k + 1
        if flag in _POWERSHELL_STOPS or flag and ("file".startswith(flag) or "encodedcommand".startswith(flag)):
            return len(words)
        k += 1 + (flag in _POWERSHELL_VALUES)
    return len(words)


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


_OPTIONS_ARRAY = re.compile(r"(?:(?:^|[;&|()\n])[ \t]*|(?<![^\s;&|()])(?P<word>[^\s;&|()]+)[ \t]+)options\+?=\((?P<pairs>[^)]*)")
_OPTIONS_SCALAR = re.compile(r"(?<![^\s;&|()])options\+?=(?!\()")
_MORE = re.compile(r"[^\s;&|()]*[ \t]+[^\s;&|()]")  # another word after this one, in the same simple command
_MORE_OR_AND = re.compile(r"[^\s;&|()]*(?:[ \t]+[^\s;&|()]|[ \t]*&&)")
# Words after which `options=1` is still an assignment, or a declaration of it, which zsh fails on as one.
_ASSIGNING = frozenset({"export", "typeset", "local", "declare", "readonly", "integer", "float", "nocorrect", "then",
                        "do", "else", "if", "elif", "while", "until", "!", "{"})


def _options_stop(pairs: str) -> bool:
    """Do these `options=(...)` pairs turn zsh's running off: `exec off` or `noexec on`, the name in any case or
    spelling, or leave a name with no value, which zsh fails on? zsh takes no value but `on` and `off`."""
    words = re.sub(r"['\"]", "", pairs).split()
    found = dict(zip((word.lower().replace("_", "") for word in words[::2]), words[1::2]))
    return len(words) % 2 == 1 or found.get("exec") == "off" or found.get("noexec") == "on"


def _options_array_stops(found: re.Match) -> bool:
    """Does this `options=(...)` stop zsh, or the whole line? Its pairs may turn running off, and after a command word
    it is a syntax error in bash, or a declaration (`export`, `typeset`) of the array zsh fails on."""
    word = found["word"]
    plain = (word is None or word in ("then", "do", "else", "!", "{", "time", "if", "elif", "while", "until", "nocorrect")
             or re.fullmatch(r"\w+=[^(]*", word))
    return not plain or _options_stop(found["pairs"])


def _assigns_options(command: str) -> bool:
    """Is a plain `options=value` assigned here, which zsh fails on: at a command's start, after other assignments or
    flags, or after a word that keeps it an assignment (`if`, `export`, `typeset -g`)? It looks back 256 characters."""
    for found in _OPTIONS_SCALAR.finditer(command):
        before = command[max(0, found.start() - 256):found.start()]
        words = re.split(r"[;&|()\n]", before)[-1].split()
        while words and (words[-1].startswith("-") or re.fullmatch(r"\w+=.*", words[-1])):
            words.pop()
        if not words or words[-1] in _ASSIGNING or words[-2:-1] == ["repeat"] and words[-3:-2] in ([], ["{"]):
            return True
        if words[-1] == "time" and _MORE.match(command, found.end()) or words[-1] in ("eval", "builtin", "command") \
                and _MORE_OR_AND.match(command, found.end()):
            return True  # `eval options=1 pytest` and `eval options=1 && pytest` fail before pytest; `; pytest` runs it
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


def _stops(words: list[str], depth: int = 0) -> bool:
    """Does this simple command stop the shell running what follows: `set -n` or zsh's noexec, past the words that
    leave it the shell's own (`builtin`, `command -p`, `x=1`, `{`, `then`, zsh's `repeat 2`), and inside `eval`?"""
    k = _command_at(words)
    if k >= len(words):
        return False
    if words[k] == "eval":
        return depth < _NESTING and any(_stops(part, depth + 1) for part in _parts(" ".join(words[k + 1:])))
    return words[k] == "set" and _noexec(words, k) or _zsh_noexec(words[k:])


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


def _zsh_noexec(words: list[str]) -> bool:
    """May zsh's `setopt`, `unsetopt`, `set`, `emulate` or `options` here stop it running what follows: noexec, or
    `-t` and `onecmd`, which end the shell after one command (`emulate` takes only noexec)? zsh reads an option name
    without case or underscores, `no` before it turns it off, and a flag word may name it by its letter."""
    names = [word.lower().replace("_", "") for word in words]
    if names[0].startswith("options["):
        key, _, value = words[0][len("options["):].partition("]=")  # before a command, it is that command's alone
        return len(words) == 1 and _options_stop(f"{key} {value or '_'}")
    stops = {"noexec", "singlecommand", "onecmd"}
    if words[0] == "emulate":
        return any(re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*", flag) or flag == "-o" and name == "noexec"
                   or flag == "+o" and name == "exec" for flag, name in zip(words[1:], names[2:] + [""]))
    if words[0] in ("setopt", "unsetopt"):
        return (any(word[:1] in ("-", "+") for word in words[1:])
                or ("noexec" in names[1:] if words[0] == "setopt" else "exec" in names[1:]))
    if words[0] != "set":
        return False
    for n, flag in enumerate(words[1:words.index("--")] if "--" in words else words[1:], 1):
        if not re.fullmatch(r"[-+][a-zA-Z]+", flag):
            continue
        letters, _, joined = flag[1:].partition("o")  # `-oerrexit` names an option; its `t` is no flag
        name = joined.lower().replace("_", "") if joined else names[n + 1] if n + 1 < len(names) else ""
        if flag[0] == "-" and ("t" in letters or "o" in flag and name in stops) or flag[0] == "+" and "o" in flag and name == "exec":
            return True
    return False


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


_POWERSHELL_ENV = re.compile(r"\$(?:env:(\w+)|\{env:(\w+)\})", re.IGNORECASE)
_MOVES = {"cd", "pushd"}
_POWERSHELL_MOVES = _MOVES | {"set-location", "sl", "chdir", "push-location"}
# A command with none of these names, quotes and escapes dropped, has no move for `_moved_to` to read.
_MOVE_NAME = re.compile("|".join(map(re.escape, sorted((*_POWERSHELL_MOVES, "pop-location", "popd")))))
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
        if not (base or os.path.isabs(path)):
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
                word if not _SCRIPT.fullmatch(word) or (at := real(word, base)) is None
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


def _check_started_in(hook_input: dict, tail: str, since: float, read: dict | None = None) -> float:
    """When the last check command that ran after `since` started, in a transcript's tail. 0 for none. `read` holds what
    this hook run already read, by call."""
    # Newest first: once the hook run's budget is spent, the commands left unread are the oldest, and count as no check.
    rows = []
    for stamp, block in _stamped(tail, '"command"'):
        command = block["input"].get("command") if isinstance(block.get("input"), dict) else None
        if isinstance(command, str) and command.strip():
            rows.append((stamp, block, command, block["id"] if isinstance(block.get("id"), str) else None))
    last = {call: i for i, (*_, call) in enumerate(rows)}  # a repeated id is read from its newest row only, whatever its stamp
    found = [row for i, row in enumerate(rows) if row[0] >= since - _SAME_MESSAGE_SLACK and (row[3] is None or last[row[3]] == i)]
    refused = transcript.rows(tail).refused({call for *_, call in found})  # one scan of the tail for every command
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
    return any(isinstance(task, dict) and task.get("type") not in _WATCHERS
               for task in hook_input.get("background_tasks") or [])


@_one_run
def before_stop(hook_input: dict, settings: Settings) -> str | None:
    if hook_input.get("stop_hook_active") or settings.mode != "auto" or not settings.verify_gate \
            or still_running(hook_input):
        return None
    return unverified_edit(hook_input)
