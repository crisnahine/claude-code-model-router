"""The check before a turn ends: it asks once and then lets go."""
from __future__ import annotations

import bisect
import datetime as _dt
import errno
import fnmatch
import functools
import os
import re
import shlex
import stat
import sys
import time
from pathlib import Path
from typing import Iterator, NamedTuple

from . import session, store
from . import config as cfg
from .settings import Settings

# A script named for a check: test_api.py, run_checks.sh, run_checks.ps1, lint.sh, verify.sh. `checkout.sh`, `verify-token.js` and
# `lint_fix.py` are not.
_SCRIPT = re.compile(r"(?:\S*/)?(?:(?:tests?|checks?|spec|lint(?![_.-]fix\b)|type-?check)(?:[_.-][\w.-]*)?"
                     r"|[\w.-]*[_.-](?:tests?|checks?|specs?|lint|type-?check)|verify|validate)\.(?:py|[cm]?js|ts|rb|sh|ps1|cmd|bat)")
_TASK = re.compile(r"(?:tests?|lint|type-?check|check|vet|verify|validate|spec|clippy|nextest|analyze|credo|dialyzer"
                   r"|detekt)(?:[:_-][\w:.-]*)?")
_RUNNERS = {"pytest", "py.test", "unittest", "tox", "nox", "jest", "vitest", "mocha", "rspec", "phpunit", "ctest",
            "tsc", "mypy", "pyright", "ruff", "eslint", "flake8", "pylint", "clippy", "golangci-lint", "rubocop",
            "basedpyright", "bandit", "behave", "ava", "jasmine", "oxlint", "stylelint", "vue-tsc", "svelte-check",
            "staticcheck", "gotestsum", "ginkgo", "govulncheck", "standardrb", "brakeman", "cucumber", "phpstan",
            "psalm", "phpcs", "pest", "ktlint", "detekt", "clang-tidy", "cppcheck", "swiftlint", "hlint", "shellcheck",
            "bats", "tflint", "hadolint", "actionlint", "yamllint", "markdownlint", "markdownlint-cli2"}
# The subcommands that check: `playwright install`, `cypress open`, `pre-commit install` and `biome format` don't.
_SUBCOMMAND = {"playwright": ("test",), "cypress": ("run",), "pre-commit": ("run",), "biome": ("check", "lint", "ci"),
               "ty": ("check",), "srb": ("tc", "typecheck"), "pyre": ("check",)}
_FORMATTERS = {"black", "prettier", "isort", "rustfmt", "cargo fmt", "ruff format", "terraform fmt", "dotnet format",
               "mix format", "deno fmt"}
_FORMAT_CHECKS = {"--check", "-check", "--check-only", "--check-formatted", "--verify-no-changes"}
_TASK_FIRST = {"cargo", "go", "dotnet", "swift", "mix", "deno", "bazel", "bazelisk", "flutter", "dart", "rails",
               "manage.py", "artisan", "hatch", "stack", "cabal", "meson", "terraform"}  # the first argument names the task
_TASK_ANY = {"make", "gmake", "just", "mvn", "mvnw", "gradle", "gradlew", "rake", "sbt", "zig", "turbo", "nx", "lerna",
             "xcodebuild", "ninja"}
_PACKAGE_MANAGERS = {"npm", "pnpm", "yarn", "bun"}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
_WINDOWS_SHELLS = {"cmd", "powershell", "pwsh"}
# Each package manager's flags that take a value; any other flag is a switch (`-w` is a workspace in npm, the root in pnpm).
_VALUE_FLAGS = {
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
                "--fixtures", "--markers", "--showConfig", "--init", "--install-types", "--auto-gen-config",
                "--dry-run", "--just-print", "--recon"}
# Each wrapper's own arguments before the command it runs: a container or service, a time limit.
_WRAPPERS = {**dict.fromkeys(("sudo", "env", "time", "nice", "nohup", "stdbuf", "xargs", "npx", "pnpx", "bunx",
                              "uvx", "nyc", "c8", "if", "then", "else", "elif", "do", "while", "until", "!", "{",
                              "command", "exec", "eval", "watch", "xvfb-run", "cross-env", "caffeinate", "unbuffer",
                              "chronic", "ionice", "arch", "elixir -S", "devbox run",
                              "uv run", "uv tool run", "pipx run", "poetry run", "pipenv run", "pdm run", "hatch run",
                              "rye run", "conda run", "mamba run", "pixi run", "bundle exec", "rbenv exec",
                              "asdf exec"), 0),
             **dict.fromkeys(("timeout", "rvm", "nvm exec", "mise exec", "mise x", "docker exec", "docker run",
                              "docker compose run", "docker compose exec", "docker-compose run", "docker-compose exec",
                              "podman exec", "podman run", "kubectl exec", "direnv exec", "nix develop", "nix shell",
                              "flock", "script"), 1),
             **dict.fromkeys(("command -v", "command -V"), None)}  # these only say where a command is
# The flag whose value is a whole command line, read as `sh -c` reads one.
_LINE_FLAGS = {"nix-shell": ("--run", "--command"), "env": ("-S", "--split-string")}
_COMMANDS = (_RUNNERS | set(_SUBCOMMAND) | _TASK_FIRST | _TASK_ANY | _PACKAGE_MANAGERS | _SHELLS | set(_INLINE)
             | set(_WINDOWS_SHELLS)
             | set(_LINE_FLAGS) | {key.split()[0] for key in (*_WRAPPERS, *_FORMATTERS)} | {"coverage"})
_PYTHON = re.compile(r"py(?:thon[\d.]*)?")  # `py` is the Windows launcher
_VARIABLE = re.compile(r"\$\{?\w+\}?")  # "$PY -m pytest": a variable that holds the interpreter
_ASSIGN = re.compile(r"[A-Za-z_]\w*\+?=")
_HEREDOC = re.compile(r"(?<!<)<<(?!<)(-?)[ \t]*\\?(['\"]?)([^\s'\"<>|&;()]+)\2")
_SEPARATORS = frozenset(";&|()`\n")
# A message's tool_use rows are stamped before its Edit's PostToolUse records the edit.
_SAME_MESSAGE_SLACK = 5
# A session can be resumed days later with an edit still unchecked, so its record outlives the day a route is kept.
_EDITS_KEPT = 30 * 24 * 3600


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

    def change(entry: dict) -> None:
        # An agent's edit marks the batch as an agent's until something checks it.
        unchecked = store.stamp(entry.get("edited_at")) > store.stamp(entry.get("verified_at"))
        entry.update(edited_at=store.now(), by_agent=by_agent or (unchecked and entry.get("by_agent") is True),
                     tool_wrote=(_by_tool(entry) + wrote)[-_TOOL_WROTE_KEPT:])

    store.mutate_entry("edits", hook_input.get("session_id"), change, max_age=_EDITS_KEPT)


_TOOL_WROTE_KEPT = 100


def _by_tool(entry: dict) -> list:
    """The change time and size each file had after a file tool wrote it, for the latest writes. A file still at
    one of these was not changed by a shell, whichever agent's command was running."""
    kept = entry.get("tool_wrote")
    return [pair for pair in kept if isinstance(pair, list) and len(pair) == 2
            and all(isinstance(n, (int, float)) for n in pair)] if isinstance(kept, list) else []


def _native(path: str, windows: bool = os.name == "nt") -> str:
    """Git Bash's `/c/Users/me` as the `c:/Users/me` Windows reads. Elsewhere, the path as it is."""
    # shortcut: a one-letter folder at a drive's root, named this way in PowerShell, reads as a drive too.
    return re.sub(r"^/([A-Za-z])(?:/|$)", r"\1:/", path) if windows else path


def _own_home(path: str) -> str:
    r"""`~`, `~/path` and `~\path` as the user's home. A `~name` stays as written, since ntpath guesses a folder for any name."""
    return os.path.expanduser(path) if path == "~" or path.startswith(("~/", "~\\")) else path


def _in_project(hook_input: dict, path: str) -> bool:
    """Under the hook's cwd or the session's starting project root, since cwd can move into
    a subfolder. Hook input doesn't list --add-dir directories, so files there count only
    while cwd is inside one."""
    if "\0" in path:  # Python 3.13 on Windows resolves it no further, so it can't be compared with the project
        return True
    cwd = cfg.project_dir(hook_input)
    roots = [cwd, *([Path(os.environ["CLAUDE_PROJECT_DIR"])] if os.environ.get("CLAUDE_PROJECT_DIR") else [])]
    try:
        target = (cwd / _own_home(path)).resolve()
        return any(target.is_relative_to(root.resolve()) for root in roots)
    except (OSError, RuntimeError, ValueError):
        return True


def note_check(session_id: str | None) -> None:
    store.update_entry("edits", session_id, verified_at=store.now())


def agent_finished(hook_input: dict, tail: str | None = None) -> str | None:
    """A subagent's commands are in its own transcript, which the Stop check doesn't read. A reviewer started
    after the edit that read files checked it too. Returns the note kept for the main conversation about what the
    agent's shell changed, if this stop made one. `tail` is the end of that transcript when the caller has read it."""
    shell = _shell(hook_input, tail)
    wrote = _note_work(hook_input, shell)
    # A report handed back was noted at the hand-back itself, before the prompt that carries it.
    handed = any(block.get("name") == "SubagentHandback" for _, block in session.tool_calls(shell.tail, '"SubagentHandback"'))
    note = None if handed else _unnamed(hook_input, shell)
    if note:  # an agent that is sent a message stops again, and that stop scans nothing new
        _keep_scan(hook_input, shell, wrote)
    return note


def _note_work(hook_input: dict, shell: _Shell) -> float:
    """Counts what the agent's shell changed as an edit, or what the agent checked as checked. Returns when its
    shell last changed a file that no check covers, else 0."""
    session_id = hook_input.get("session_id")
    wrote = _wrote_unchecked(hook_input, shell)
    if wrote:
        # Stamped when the file changed, so a check another agent ran after that still covers it.
        store.mutate_entry("edits", session_id, lambda entry: entry.update(
            edited_at=max(wrote, store.stamp(entry.get("edited_at"))), by_agent=True))
        return wrote
    entry = store.load_entry("edits", session_id)
    edited = store.stamp(entry.get("edited_at"))
    if edited <= store.stamp(entry.get("verified_at")):
        return 0.0
    if (_check_started_in(hook_input, shell.tail or "", edited) or _reviews(hook_input.get("agent_type"))
            and shell.started >= edited - _SAME_MESSAGE_SLACK and _read_since(shell.tail, edited)):
        store.mutate_entry("edits", session_id, lambda entry: entry.update(
            verified_at=max(edited, store.stamp(entry.get("verified_at")))))
    return 0.0


_TAIL = 1024 * 1024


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


def _scanned(entry: dict) -> list:
    """The agents of this session a disk scan has covered: each with when its latest shell call started and
    what `_wrote_unchecked` made of the scan."""
    kept = entry.get("scanned")
    return [mark for mark in kept if isinstance(mark, list) and len(mark) == 3
            and isinstance(mark[2], (int, float))] if isinstance(kept, list) else []


# A mark is read by the same agent's next hook, seconds later, and a lost one costs only a second scan.
_SCANNED_KEPT = 20


def _keep_scan(hook_input: dict, shell: _Shell, wrote: float) -> None:
    """Keeps what this hook's scan found for the agent's next hook, which then acts on it without a scan of its own."""
    agent = hook_input.get("agent_id")
    if shell.covers:
        store.mutate_entry("edits", hook_input.get("session_id"), lambda entry: entry.update(scanned=(
            [mark for mark in _scanned(entry) if mark[0] != agent] + [[agent, shell.covers, wrote]])[-_SCANNED_KEPT:]))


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
    """The text with each `Invoke-Command` that has no `-AsJob` after it in its statement blanked to `x`s. Done
    once per statement: a lookahead from every command name to the statement's end is quadratic."""
    asjobs = [found.start() for found in _ASJOB.finditer(text)]
    ends = [found.end() for found in _STATEMENT_RUN.finditer(text)]

    def blank(found: re.Match) -> str:
        after = bisect.bisect_left(asjobs, found.end(2))
        started = after < len(asjobs) and asjobs[after] <= ends[bisect.bisect_left(ends, found.end(2))]
        return found.group() if started else found.group(1) + "x" * len(found.group(2))
    return _INVOKE_COMMAND.sub(blank, text)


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


def _bare(command: str, powershell: bool = False) -> str:
    """The command with its quoted text and its arithmetic taken out. A `$(...)` inside double quotes is a command
    again, so quotes inside it open and close on their own. In PowerShell a bare `((` is two groups, not arithmetic."""
    out, inside, i, escaped = [], [], 0, -1  # `inside` holds each quote, `$(` and `(` still open
    # A `#` inside `${...}` is no comment: the nearest of `${` and `}` before it tells whether one is open.
    braces = [(m.start(), m.group() == "${") for m in re.finditer(r"\$\{|\}", command)] if "#" in command else []
    while i < len(command):
        char, top = command[i], inside[-1] if inside else ""
        if top == "'":
            if char == "'":
                inside.pop()
        elif char == "\\" or (char == "`" and powershell):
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
        elif char in "'\"":
            inside.append(char)
        elif char == "(":
            inside.append(char)
            out.append(char)
        elif char == ")" and top in ("$(", "("):
            inside.pop()
            out.append(char)
        else:
            out.append(char)
        i += 1
    return "".join(out)
# A FAT or network folder keeps a change time to a second or two, rounded down, so a file a short command wrote
# can read as changed just before the command started.
_COARSE = 2.0


def _shell(hook_input: dict, tail: str | None = None) -> _Shell:
    transcript = hook_input.get("agent_transcript_path")
    tail = session.transcript_tail(transcript, _TAIL) if tail is None else tail
    try:
        whole = os.path.getsize(os.path.expanduser(str(transcript or ""))) <= _TAIL
    except (OSError, ValueError):
        whole = False
    heredoc, calls, checks, background = 0.0, {}, [], set()
    for stamp, block in _stamped(tail, '"command"'):
        given = block.get("input") if isinstance(block.get("input"), dict) else {}
        command = given.get("command")
        if not isinstance(command, str) or not command.strip():
            continue
        call = block["id"] if isinstance(block.get("id"), str) else f"#{len(calls)}"
        calls[call] = stamp
        if isinstance(block.get("id"), str) and _project_check(hook_input, command, block.get("name") == "PowerShell"):
            checks.append(call)
        elif given.get("run_in_background") is True or _detaches(command, block.get("name") == "PowerShell"):
            background.add(call)
        if _heredoc_writes(hook_input, command, block.get("name") == "PowerShell"):
            heredoc = max(heredoc, stamp)
    started, now, finished = _started(transcript), store.now(), _finished(tail, background)
    ran = {call: (start, finished.get(call) or (now if call in background else end))
           for call, (start, end) in zip(calls, _ran_until(tail, calls))}
    background -= set(finished)
    # An agent can meet two or three hooks: a hand-back, a stop, a stop again after a message. One scan covers its
    # shell calls until it runs another, unless one runs in the background and can still change a file.
    agent, latest = hook_input.get("agent_id"), round(max(calls.values(), default=0.0), 3)
    found = None if background else next((mark[2] for mark in _scanned(store.load_entry("edits", hook_input.get("session_id")))
                                          if mark[:2] == [agent, latest]), None)
    scan = bool(calls and started and found is None)
    return _Shell(tail, ran, checks, heredoc, _changed_on_disk(hook_input, started) if scan else [], whole, started,
                  0.0 if whole or not calls else min(calls.values()),
                  latest if scan and not background and isinstance(agent, str) else 0.0, found)


def _by_shell(entry: dict, shell: _Shell, unseen: bool = False) -> list:
    """The changed files that changed while one of the agent's shell calls ran and that no file tool wrote. A change
    at any other time is someone else's: the person's editor, the main conversation, another agent. `unseen` also
    keeps a change from before the part of a long transcript that was read, where no call can be ruled out."""
    by_tool, ran = _by_tool(entry), _spans((start - _COARSE, end) for start, end in shell.ran.values())
    return [(at, path, size) for at, path, size in shell.changed
            if (_within(at, ran) or unseen and at < shell.unseen)
            and not any(abs(wrote - at) < 0.01 and was == size for wrote, was in by_tool)]


def _spans(windows) -> tuple[list, list]:
    """The starts and the ends of the windows, in order, with ones that overlap made one. An agent can make
    thousands of calls and a formatter can change thousands of files, so each file is looked up, not compared."""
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
    """When an agent's shell last changed a project file that no check has run on since, else 0. No Edit or Write
    ran, so this is the only record: a heredoc the command shows (`cat > notes.md <<EOF`), or a file a script
    wrote, which only the disk shows. A file that changed while a check command ran is that check's own output."""
    if shell.found is not None:
        return shell.found
    entry = store.load_entry("edits", hook_input.get("session_id"))
    checked = store.stamp(entry.get("verified_at"))
    checking = _spans((shell.ran[call][0] - _COARSE, shell.ran[call][1]) for call in shell.checks)
    wrote = max([shell.heredoc, *(at for at, _, _ in _by_shell(entry, shell, unseen=True)
                                  if at > checked and not _within(at, checking))])
    return 0.0 if not wrote or _check_started_in(hook_input, shell.tail or "", wrote + _SAME_MESSAGE_SLACK) else wrote


def handing_back(hook_input: dict) -> str | None:
    """The note kept for the main conversation about an agent that is handing its report back, if this made one.
    Its shell's work is counted here as well, so the stop that follows scans nothing."""
    shell = _shell(hook_input)
    wrote = _note_work(hook_input, shell)
    note = _unnamed(hook_input, shell)
    _keep_scan(hook_input, shell, wrote)
    return note


_SAFE_NAME = re.compile(r"[\w./@+()\[\]-]{1,160}", re.ASCII)
_AGENT_NAME = re.compile(r"[\w-]{1,80}", re.ASCII)
_NAMES_SHOWN = 8
_ASKED_KEPT = 100
# Claude Code cuts a hook's additionalContext at 10,000 characters, and the Stop ask can share it. The longest
# line is 3,101 characters, and a line waits only seconds, for the hook that brings the agent's report.
_TELL_CHARS = 6000


def _asked(entry: dict) -> list:
    """The agents of this session whose shell's changes were already noted."""
    kept = entry.get("asked")
    return [agent for agent in kept if isinstance(agent, str)] if isinstance(kept, list) else []


def _waiting(entry: dict) -> list:
    """The notes the main conversation has not been told yet."""
    kept = entry.get("tell")
    return [note for note in kept if isinstance(note, str)] if isinstance(kept, list) else []


def _newest(lines: list) -> list:
    """The newest of these lines that fit in `_TELL_CHARS` together."""
    kept, room = [], _TELL_CHARS
    for line in reversed(lines):
        room -= len(line)
        if room < 0:
            break
        kept.append(line)
    return kept[::-1]


def told(session_id: str | None) -> str | None:
    """The notes waiting for the main conversation, taken out so each is told once."""
    if not _waiting(store.load_entry("edits", session_id)):
        return None
    taken: list = []
    saved = store.mutate_entry("edits", session_id, lambda kept: (taken.extend(_waiting(kept)), kept.pop("tell", None)))
    return " ".join(taken) if saved == "saved" and taken else None


def _shown(path: str, root: Path) -> str:
    try:
        return os.path.relpath(path, root).replace(os.sep, "/")
    except ValueError:  # on Windows, a file on another drive than the project
        return Path(path).as_posix()


def _unnamed(hook_input: dict, shell: _Shell) -> str | None:
    """Keeps a note for the main conversation, once for each agent: the project files that changed while the
    agent's shell commands ran and that no file tool wrote. The main conversation reads the report, not the disk,
    and a report that names a file can still say it is untouched, so the note comes from the disk, not from the report."""
    session_id, agent = hook_input.get("session_id"), hook_input.get("agent_id")
    entry = store.load_entry("edits", session_id)
    if not isinstance(agent, str) or agent in _asked(entry):
        return None
    changed = {path: at for at, path, _ in _by_shell(entry, shell)}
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
    if store.mutate_entry("edits", session_id, lambda kept: kept.update(
            asked=(_asked(kept) + [agent])[-_ASKED_KEPT:], tell=_newest(_waiting(kept) + [note]))) != "saved":
        return None
    return note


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
    """The lines of a PowerShell command that are not the text inside a here-string, the ones that open and close
    one included. Empty when the command holds no here-string."""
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
    """Where a PowerShell line leaves the working directory, relative to the project, given where it was.
    `pushed` holds the folder each push left, for a pop to go back to."""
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


def _heredoc_writes(hook_input: dict, command: object, powershell: bool = False) -> bool:
    """Does this shell command write a project file through a heredoc, as `cat > notes.md <<EOF` does, or, in
    PowerShell, from a here-string?"""
    if not isinstance(command, str) or not powershell and "<<" not in command:
        return False
    # A lone `<<` has no heredoc before it to hide its line.
    lines = command.splitlines() if powershell else (_without_heredocs(command) if command.count("<<") > 1 else command).split("\n")
    readable = _outside_here_strings(lines) if powershell else set()
    moves = powershell and _MOVE_NAME.search(command.translate(_UNQUOTE).lower())  # no move word, no move to track
    base, pushed = None, []
    for n, line in enumerate(lines):
        if n in readable:
            if n and n - 1 not in readable:  # a closing `"@` would pair with a quote after it
                line = line.lstrip()[2:]
            targets = []
            for statement in filter(None, _STATEMENT.findall(line)):  # a move counts only for what comes after it
                targets += [os.path.join(_native(base), path) if base else path for path in _here_string_targets(statement)]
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
        if any(not path.startswith("/dev/") and not re.search(r"[$`]", path) and _in_project(hook_input, path)
               for path in targets):
            return True
    return False


def _ran_until(tail: str | None, started: dict) -> list[tuple[float, float]]:
    """When each of these tool calls started and ended. One with no result in the transcript yet ended when
    the next call started, or is still running."""
    ended, later = {}, sorted(stamp for stamp, _ in _stamped(tail, '"tool_use"'))
    for line in (tail or "").split("\n") if started else []:
        if '"tool_result"' not in line:
            continue
        try:
            row = store.loads(line)
            content, at = row["message"]["content"], _time(str(row.get("timestamp", "")))
        except (ValueError, KeyError, TypeError):
            continue
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("tool_use_id") in started:
                ended[block["tool_use_id"]] = at
    return [(start, ended.get(call) or next((stamp for stamp in later if stamp > start), store.now()))
            for call, start in started.items()]


def _finished(tail: str | None, calls: set) -> dict:
    """When Claude Code told the agent each of these background calls had ended."""
    ended: dict = {}
    for line in (tail or "").split("\n") if calls else []:
        # A tool row can quote a notice, and only Claude Code's own row is one.
        if "<task-notification>" not in line or '"tool_use"' in line or '"tool_result"' in line:
            continue
        try:
            at = _time(str(store.loads(line).get("timestamp", "")))
        except (ValueError, AttributeError):
            continue
        for call in calls:
            if f"<tool-use-id>{call}</tool-use-id>" in line:
                ended.setdefault(call, at)
    return ended


_STAMP = re.compile(r'"timestamp"\s*:\s*"([^"]+)"')


def _time(text: str) -> float:
    return _dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def _started(transcript_path: object) -> float:
    """When a transcript begins, or 0 when it can't be read."""
    try:
        with open(os.path.expanduser(str(transcript_path or "")), "rb") as fh:
            found = _STAMP.search(fh.read(256 * 1024).decode("utf-8", "replace"))
        return _time(found.group(1)) if found else 0.0
    except (OSError, ValueError):
        return 0.0


# Folders that hold dependencies, caches and build output, not an agent's work.
_NOT_WORK = frozenset({"node_modules", "__pycache__", "venv", "target", "dist", "build", "vendor"})
# Git matches ignore rules without case where the file system folds it, as on Windows and macOS.
# shortcut: by system, not by volume. Read git's core.ignorecase once a case-sensitive macOS volume matters.
_FOLDS = os.name == "nt" or sys.platform == "darwin"
# The scan stops at whichever comes first, so a slow disk or a long .gitignore can't run the hook into its timeout.
_SCAN_LIMIT, _SCAN_SECONDS = 20000, 3.0


def _changed_on_disk(hook_input: dict, since: float) -> list[tuple[float, str, int]]:
    """The time, path and size of each project file changed after `since`, less what the project's .gitignore leaves out.
    A project past the scan limit reads as whatever the scan reached, and a home folder or a drive root is never scanned."""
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


def _scan(root: Path, since: float, now: float) -> list[tuple[float, str, int]]:
    stop_at = time.monotonic() + _SCAN_SECONDS
    found, seen, todo, rules = [], 0, [str(root)], _ignore_rules(root)
    while todo:
        try:
            with os.scandir(todo.pop()) as entries:
                for entry in entries:
                    seen += 1
                    if seen > _SCAN_LIMIT or time.monotonic() > stop_at:
                        return found
                    if entry.name.startswith("."):
                        continue
                    parts = entry.path[len(str(root)) + 1:].replace(os.sep, "/").split("/")
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            name = entry.name.lower() if _FOLDS else entry.name
                            if name not in _NOT_WORK and not _ignored(parts, rules, True) and not _junction(entry):
                                todo.append(entry.path)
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


def _junction(entry) -> bool:
    """A Windows junction, which `is_dir(follow_symlinks=False)` reads as a plain folder. One can point at a parent."""
    if hasattr(entry, "is_junction"):  # Python 3.12
        return entry.is_junction()
    # The tag of a junction, IO_REPARSE_TAG_MOUNT_POINT. A cloud folder such as OneDrive's has another and is scanned.
    return getattr(entry.stat(follow_symlinks=False), "st_reparse_tag", 0) == 0xA0000003


def _ignore_rules(root: Path) -> list[_Rule]:
    """The project's top .gitignore. Each name is matched alone, as fnmatch reads it, so no pattern can make a
    match run long."""
    # shortcut: one file, no escapes. Read nested .gitignore files once a project's ignored output still shows up.
    head = store.read_head(root / ".gitignore", _IGNORE_READ) or b""
    rules = []
    for line in (line.strip() for line in head.decode("utf-8-sig", "replace").splitlines()[:_IGNORE_RULES]):
        pattern = line.lstrip("!").rstrip("/")
        split = pattern.strip("/").split("/")
        split = [name for at, name in enumerate(split) if name != "**" or not at or split[at - 1] != "**"]
        if not pattern.strip("/") or line.startswith("#") or len(line) > _IGNORE_LINE or len(split) > _IGNORE_NAMES:
            continue
        try:
            names = tuple(None if name == "**" else re.compile(fnmatch.translate(name), re.IGNORECASE if _FOLDS else 0)
                          for name in split)
        except re.error:
            continue
        if len(names) > 1 and names[-1] is None:  # `docs/**` is what is inside docs, not docs itself
            names = names[:-1] + (re.compile(fnmatch.translate("*")), None)
        rules.append(_Rule(names, "/" not in pattern and names[0] is not None, line.endswith("/"), line.startswith("!")))
    return rules


def _ignored(parts: list[str], rules: list[_Rule], folder: bool) -> bool:
    """Does the last rule that matches this file or folder leave it out? The folders above it were tried on the way down."""
    ignored = False
    for rule in rules:
        if (folder or not rule.folders) and (rule.names[0].match(parts[-1]) if rule.anywhere else _fits(rule.names, parts)):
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
    """Each tool_use block in a transcript's tail with the time of its row. Rows with no readable time are skipped."""
    for row, block in session.tool_calls(tail, marker):
        try:
            yield _time(str(row.get("timestamp", ""))), _slashed(block)
        except ValueError:
            continue


def _slashed(block: dict) -> dict:
    """A PowerShell call with its backslashes as slashes: there a backslash splits a path and escapes nothing."""
    given = block.get("input")
    if block.get("name") != "PowerShell" or not isinstance(given, dict) or not isinstance(given.get("command"), str):
        return block
    return {**block, "input": {**given, "command": given["command"].replace("\\", "/")}}


def _calls_since(tail: str | None, marker: str, since: float) -> Iterator[dict]:
    """The tool_use blocks in a transcript's tail stamped at or after `since`."""
    return (block for stamp, block in _stamped(tail, marker) if stamp >= since - _SAME_MESSAGE_SLACK)


def _read_since(tail: str | None, since: float) -> bool:
    return any(block.get("name") in ("Read", "Grep", "Glob") for block in _calls_since(tail, '"tool_use"', since))


def is_check(command: str, rewrite=None) -> bool:
    """Does a part of this shell command, split as the shell splits it, run a check tool past any wrappers
    (`sudo`, `npx`, `uv run`, `docker exec`)? A tool named anywhere else, as in `pip install pytest`, a quoted
    message or a heredoc's lines, is only a mention, unless it follows a `--`. `rewrite` changes the split words
    first, here and in a command a shell's `-c` holds."""
    try:
        parts = _parts(_without_heredocs(command))
        return any(_runs_check(words, _find(words, 0, 0, _known), rewrite) for words in (rewrite(parts) if rewrite else parts))
    except RecursionError:  # a command nested past the stack, as `cmd /c ` repeated 400 times, is read as no check
        return False


def _parts(command: str) -> list[list[str]]:
    """The command's simple commands as words, split at separators outside quotes, with quotes, comments and
    redirection targets removed."""
    parts: list[list[str]] = []
    words: list[str] = []
    word: str | None = None
    quote, i, target = None, 0, False
    while i < len(command):
        c = command[i]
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
            if i < len(command) and command[i] != "\n":
                word = (word or "") + command[i]
        elif c in "'\"":
            quote, word = c, word or ""
        elif c == "#" and word is None:
            end = command.find("\n", i)
            i = len(command) if end < 0 else end
            continue
        elif c in " \t\r<>" or c in _SEPARATORS:
            if word is not None:
                if not target:
                    words.append(word)
                word, target = None, False
            if c in "<>":
                target = True
            elif c in _SEPARATORS:
                target = False
                if words:
                    parts.append(words)
                    words = []
        else:
            word = (word or "") + c
        i += 1
    if word is not None and not target:
        words.append(word)
    if words:
        parts.append(words)
    return parts


def _without_heredocs(command: str) -> str:
    """The command without the lines a heredoc feeds to a program, unless that program is a shell."""
    if "<<" not in command:
        return command
    kept: list[str] = []
    waiting: list[tuple[str, str]] = []
    open_: list[str] = []
    for line in command.split("\n"):
        if waiting:
            dash, delimiter = waiting[0]
            line = (line.lstrip("\t") if dash else line).rstrip("\r")
            # Inside `$(...)` the closing parenthesis can follow the delimiter, and the command goes on after it.
            if line != delimiter and not ("(" in open_ and line.startswith(delimiter + ")")):
                continue
            waiting.pop(0)
            line = line[len(delimiter):]
            if waiting or not line:
                continue
        kept.append(line)
        opened = _heredocs(line, open_)
        if opened and not any(_base(words[j]) in _SHELLS for words in _parts(line)
                              for j in [_unwrap(words, _find(words, 0, 0, _known))] if j < len(words)):
            waiting = opened
    return "\n".join(kept)


def _heredocs(line: str, open_: list[str]) -> list[tuple[str, str]]:
    """The heredocs a line opens as (dash, delimiter): a `<<` outside quotes, comments and arithmetic. `open_` holds
    the quotes and parentheses still open, carried from line to line."""
    found: list[tuple[str, str]] = []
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
            found.append((m.group(1), m.group(3)))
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


def _find(words: list[str], i: int, positionals: int, wanted, values: set | None = None) -> int:
    """The index of the next command word from `i`, past assignments, `positionals` other words and flags with the value
    each takes: the next word unless it is `wanted`, or, when `values` is given, only for a flag in it."""
    while i < len(words):
        word = words[i]
        if word.startswith(("-", "+")) and len(word) > 1:
            i += 1
            if "=" not in word and i < len(words) and (word in values if values is not None else (
                    not words[i].startswith(("-", "+")) and not wanted(words[i]))):
                i += 1
        elif _ASSIGN.match(word):
            i += 1
        elif positionals and not wanted(word):
            positionals, i = positionals - 1, i + 1
        else:
            return i
    return i


def _unwrap(words: list[str], i: int) -> int:
    """The index of the command that runs once the wrappers from `i` are past."""
    while i < len(words):
        name, rest = _base(words[i]), words[i + 1:i + 3]
        key = next((k for k in (" ".join([name, *rest]), " ".join([name, *rest[:1]]), name) if k in _WRAPPERS), None)
        if key is None:
            # `op run -- pytest`: a command this module doesn't know runs the one named after its `--`.
            k = words.index("--", i + 1) if not _known(words[i]) and "--" in words[i + 1:] else len(words)
            if k + 1 < len(words) and _named(words[k + 1]):
                i = k + 1
                continue
            return i
        if _WRAPPERS[key] is None:
            return len(words)
        command = _find(words, i + key.count(" ") + 1, _WRAPPERS[key], _known, _VALUE_FLAGS.get(key))
        if any(w in _LINE_FLAGS.get(key, ()) for w in words[i + 1:command]):
            return i
        i = command
    return i


def _runs_check(words: list[str], i: int, rewrite=None) -> bool:
    """Does the command at `words[i]` run a check?"""
    while (i := _unwrap(words, i)) < len(words):
        word = words[i]
        name = _base(word)
        pair = " ".join([name, *words[i + 1:i + 2]])
        python = bool(_PYTHON.fullmatch(name) or _VARIABLE.fullmatch(word)) or pair == "coverage run"
        if name in _LINE_FLAGS:
            k = next((k for k in range(i + 1, len(words)) if words[k] in _LINE_FLAGS[name]), len(words))
            return k + 1 < len(words) and is_check(words[k + 1], rewrite)
        if name in _WINDOWS_SHELLS:
            k = (1 + next((n for n in range(i + 1, len(words)) if words[n].lower() in ("/c", "/k", "/r")), len(words))
                 if name == "cmd" else _powershell_line(words, i + 1))
            # The first word is the command, or a whole command line; a later word that holds a space or an `&` was quoted.
            return k < len(words) and is_check(" ".join([words[k], *map(shlex.quote, words[k + 1:])]), rewrite)
        if name in _SHELLS:
            for k in range(i + 1, len(words)):
                flag = words[k]
                if flag.startswith("-") and not flag.startswith("--") and "c" in flag:
                    return k + 1 < len(words) and is_check(words[k + 1], rewrite)
                if not flag.startswith(("-", "+")) and not re.fullmatch(r"[-+]\w*o", words[k - 1]):
                    return _script_runs_check(words, k)
            return False
        if python or name in _INLINE:
            k = i + (2 if pair == "coverage run" else 1)
            letters, longs = _INLINE["python" if python else name]
            while k < len(words) and words[k].startswith("-") and len(words[k]) > 1:
                flag, k = words[k], k + 1
                if flag in longs or (not flag.startswith("--") and flag[-1] in letters):
                    return False
                if name == "node" and flag == "--test":
                    return not _prints(words[k:])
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
        if _prints(rest):
            return False
        if pair in _FORMATTERS or name in _FORMATTERS:
            return any(w in _FORMAT_CHECKS for w in rest)
        if name in _RUNNERS or name.lower() == "invoke-pester":
            return True
        if name in _SUBCOMMAND:
            k = _find(words, i + 1, 0, _known)
            return k < len(words) and words[k] in _SUBCOMMAND[name]
        if name in _TASK_FIRST:
            k = _find(words, i + 1, 0, _TASK.fullmatch)
            return k < len(words) and bool(_TASK.fullmatch(words[k]))
        if name in _TASK_ANY:
            if name.endswith("make") and "-n" in rest:  # make's dry run
                return False
            # A task may carry its project, as in `gradle :app:test` or `nx run web:lint`. Gradle's build task runs
            # its check task; any other bare build only compiles.
            return any(_TASK.fullmatch(w) or _TASK.fullmatch(task := w.rsplit(":", 1)[-1])
                       or (task == "build" and name.startswith("gradle")) for w in rest)
        return _script_runs_check(words, i)
    return False


def _script_runs_check(words: list[str], i: int) -> bool:
    """A script named for a check, or a shell script given a test file to run, as in `bash run.sh tests/test_a.py`."""
    script, args = words[i], words[i + 1:]
    # A test file may carry a test's line or id: spec/a_spec.rb:12, tests/test_a.py::test_b.
    named = _SCRIPT.fullmatch(script) or (script.endswith(".sh") and any(
        _SCRIPT.fullmatch(re.split(r"[:\[]", w, maxsplit=1)[0]) for w in args))
    return bool(named) and not _prints(args)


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
    runs = {"run", "run-script", "exec", "dlx", "x", "workspace", "t"}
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
    return any(arg in _ONLY_PRINTS for arg in args)


_PATH_LIMIT = 1024  # a script path longer than this is no path a project has
_ELSEWHERE = frozenset({"docker", "docker-compose", "podman", "kubectl"})  # a path in a container is not one here


@functools.lru_cache(maxsize=1024)  # the same commands are read more than once in one hook run
def _real(path: str) -> str | None:
    try:
        return os.path.realpath(path)
    except (OSError, ValueError):
        return None


try:  # Python 3.9's realpath reads a name `lstat` can't encode as no link, and later versions raise
    os.path.realpath("/\ud800")
    _UNLINKED = (OSError, ValueError)
except (OSError, ValueError):
    _UNLINKED = (OSError,)


def _absent(path: str) -> bool | None:
    """True when nothing is at `path`, False when something is, None when the system won't say."""
    if len(path) > 32767:  # no system holds a longer one
        return True
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError as err:
        return True if err.errno == errno.ENAMETOOLONG or getattr(err, "winerror", 0) == 206 else None
    except ValueError:
        return None
    return False


# A name `_real` leaves as written below a missing folder on Windows: no device name, `:`, or trailing dot or space.
_PLAIN_NAME = re.compile(r"(?!(?:con|prn|aux|nul|com[0-9\xb9\xb2\xb3]|lpt[0-9\xb9\xb2\xb3]) *(?:\.|\Z))[\w.~ -]*[\w~-]\Z", re.I)


def _real_below(base: str, path: str) -> str | None:
    """`_real(os.path.join(base, path))` for a `base` that `_real` gave: it holds no link, so only the names of `path`
    need a look, and none below a folder that is missing."""
    nt = os.name == "nt"
    if nt:
        odd = not re.match(r"[A-Za-z]:\\", base)
    else:
        odd = base.startswith("//") or os.path.join(base, "x") != base.rstrip("/") + "/x"
    if odd or path[:1] in ("/", os.sep):  # where a join is no slash, or the path is rooted, resolve it whole
        return _real(os.path.join(base, path))
    names = re.split(r"[\\/]", path) if nt else path.split("/")
    if nt and not all(name in ("", ".", "..") or _PLAIN_NAME.match(name) for name in names):  # ntpath joins a `:` or a device name its own way
        return _real(os.path.join(base, path))
    absent = _absent(base)
    if absent is None:
        return _real(os.path.join(base, path))
    depth = int(absent)  # how many names at the end of `base` are missing; a missing start counts as one
    for i, name in enumerate(names):
        if name in ("", "."):
            continue
        if name == "..":
            if depth == 0 and nt:
                return _real(os.path.join(base, *names[i:]))
            base = os.path.dirname(base)  # out of the missing part, what is left is still a `_real` answer
            if depth > 1:
                depth -= 1
            elif depth == 1:
                absent = _absent(base)
                if absent is None:
                    return _real(os.path.join(base, *names[i + 1:]))
                depth = int(absent)
        elif depth:
            if not nt and re.search(r"[\x00\ud800-\udfff]", name):
                return _real(os.path.join(base, *names[i:]))
            base = os.path.join(base, name)
            depth += 1
        elif nt:
            return _real(os.path.join(base, *names[i:]))
        else:
            below = os.path.join(base, name)
            try:
                link, depth = stat.S_ISLNK(os.lstat(below).st_mode), 0
            except _UNLINKED:
                link, depth = False, 1
            except ValueError:
                return None
            if link:
                return _real(os.path.join(base, *names[i:]))
            base = below
    return base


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


def _project_check(hook_input: dict, command: str, powershell: bool = False) -> bool:
    """Is this command a check once a check script outside the project is set aside? An agent that writes a script
    beside the project and runs it has graded its own work. One inside the project counts: a test file an agent
    wrote there is the work's own test."""
    command = _without_here_strings(command) if powershell else command
    try:
        cwd = str(cfg.project_dir(hook_input).resolve())
        roots = [root.rstrip(os.sep) + os.sep for root in
                 (cwd, str(Path(os.environ.get("CLAUDE_PROJECT_DIR") or cwd).resolve()))]
    except (OSError, RuntimeError, ValueError):
        return is_check(command)
    if re.search(r"[)`]/", command):  # a path that starts with a command's output can't be read here
        return is_check(command)
    # A `cd` inside a group or a command's output doesn't move what follows it. A quote, a comment or a heredoc body can
    # hide the real `(`, so any one anywhere turns the following off.
    subshell = bool(re.search(r"[()]" if powershell else r"[()`]", command))

    def real(path: str, base: str | None, resolved: bool = False) -> str | None:
        """Where a word of the command points, or None when this hook can't tell. `resolved`: `base` is an answer of this."""
        try:
            if powershell:
                path = _POWERSHELL_ENV.sub(_powershell_env, path)
            path = _native(os.path.expandvars(os.path.expanduser(path)))
        except ValueError:  # a NUL or a lone surrogate
            return None
        if len(path) > _PATH_LIMIT or re.search(r"[$\0]", path):
            return None
        if not (base or os.path.isabs(path)):
            return None if base is None else ""  # "": a move was left unfollowed, so a relative path is somewhere else
        if resolved and base and not os.path.isabs(path):
            return _real_below(base, path)
        return _real(os.path.join(base or "", path))

    def without_own(parts: list[list[str]]) -> list[list[str]]:
        base, kept, resolved = cwd, [], False
        for words in parts:
            elsewhere = any(_base(word) in _ELSEWHERE for word in words)
            kept.append(words if elsewhere else [
                word if not _SCRIPT.fullmatch(word) or (at := real(word, base, resolved)) is None
                or any(os.path.normcase(at + os.sep).startswith(os.path.normcase(root)) for root in roots)
                else "true" for word in words])
            moves = _POWERSHELL_MOVES if powershell else _MOVES
            name = words[0].lower() if powershell else words[0]
            if name in moves and subshell:
                base = ""
            elif name in moves:  # a relative path after it starts there
                target = _move_target(words) if powershell else next((word for word in words[1:] if not word.startswith("-")), None)
                if target or not (powershell and name in ("push-location", "pushd")):  # a push with no path stays put
                    base = real(target, base, resolved) if target else None
                    resolved = True
        return kept
    return is_check(command, without_own)


def _check_started_in(hook_input: dict, tail: str, since: float) -> float:
    """When the last check command that ran after `since` started, in a transcript's tail. 0 for none."""
    checks = {}
    for stamp, block in _stamped(tail, '"command"'):
        command = (block.get("input") or {}).get("command") if isinstance(block.get("input"), dict) else None
        if stamp >= since - _SAME_MESSAGE_SLACK and isinstance(command, str) and _project_check(
                hook_input, command, block.get("name") == "PowerShell"):
            checks[block["id"] if isinstance(block.get("id"), str) else None] = stamp
    return max((checks[call] for call in set(checks) - _never_ran(tail, set(checks))), default=0.0)


def _never_ran(tail: str, ids: set) -> set:
    """The calls among `ids` whose result is an error other than a non-zero exit: refused, denied by a
    hook or auto mode, or never started."""
    found = set()
    for line in tail.split("\n") if ids - {None} else []:
        if '"tool_result"' not in line:
            continue
        try:
            content = store.loads(line)["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue
        for block in content if isinstance(content, list) else []:
            if (not isinstance(block, dict) or not isinstance(block.get("tool_use_id"), str)
                    or block["tool_use_id"] not in ids or block.get("is_error") is not True):
                continue
            text = block.get("content")
            if isinstance(text, list):
                text = "".join(str(p.get("text", "")) for p in text if isinstance(p, dict))
            # Bash reports a command that ran and failed as "Exit code N".
            if not str(text or "").startswith("Exit code "):
                found.add(block["tool_use_id"])
    return found


def unverified_edit(hook_input: dict) -> str | None:
    session_id = hook_input.get("session_id")
    entry = store.load_entry("edits", session_id)
    noted, verified = store.stamp(entry.get("edited_at")), store.stamp(entry.get("verified_at"))
    tail = session.transcript_tail(hook_input.get("transcript_path"), 1024 * 1024)
    if tail is None:
        return None  # no transcript, as under --no-session-persistence, so no telling whether a check ran
    # A file the main conversation wrote through a shell heredoc, which no Edit or Write hook saw.
    # Only rows with a heredoc or here-string opener are parsed: a tail of plain shell calls is most of its 1 MiB.
    opens = "\n".join(line for line in tail.split("\n") if "<<" in line or "@'" in line or '@\\"' in line)
    wrote = max((stamp for stamp, block in _stamped(opens, '"command"') if stamp > verified
                 and isinstance(block.get("input"), dict)
                 and _heredoc_writes(hook_input, block["input"].get("command"), block.get("name") == "PowerShell")), default=0.0)
    edited = max(noted, wrote)
    if edited <= verified:
        return None
    ran = _check_started_in(hook_input, tail, edited)
    note_check(session_id)  # either a check ran, or we ask once for this batch of edits
    if ran:
        return None
    checks = ("for code, the project's tests, type check or linter, and "
              f"{cfg.PLUGIN_NAME}:verifier for a check that takes more than one command; for figures or a spreadsheet, a "
              "recompute or a diff against known values")
    if entry.get("by_agent") is True and noted > verified:
        return (
            "Model Router: an agent changed project files and nothing has checked them yet, so its report is the only "
            f"word on them. The work's own check comes next: {checks}. Work with no check to run (a document, an "
            f"analysis, code that no test covers) gets a review instead: {cfg.PLUGIN_NAME}:reviewer, briefed with the "
            "request and the files, reads the work itself against its sources, and what it finds wrong goes back to "
            "the writer as a redo. A compare against the agent's report leaves the files themselves unread, and this "
            "conversation wrote the brief, so the review goes to an agent that didn't. Work that isn't finished or "
            "that waits on the user ends the turn with one line saying so."
        )
    return (
        "Model Router: project files changed since the last check and nothing has checked them yet. The work's own "
        f"check comes next: {checks}; for a document or an analysis, a reread against the request and "
        "its sources. Work that isn't finished, that waits on the user, or that has no check to run ends the turn "
        "with one line saying so."
    )


_EARLY = ("Model Router: no check has run on what the agent changed. Once the work is all in, and before the reply that "
          "ends the turn, run the tests, type check or linter that cover it, or where none does, start "
          f"{cfg.PLUGIN_NAME}:reviewer on it. Reading it over yourself counts as neither.")


def unchecked_at_return(session_id: str | None) -> str | None:
    """What to say when an agent's work comes back: no check has run on what agents changed. Not while a background
    agent still runs, and once for a batch of edits. The Stop check still asks when the turn ends with them unchecked."""
    entry = store.load_entry("edits", session_id)
    edited = store.stamp(entry.get("edited_at"))
    if entry.get("by_agent") is not True or edited <= max(store.stamp(entry.get("verified_at")), store.stamp(entry.get("early_at"))):
        return None
    if any(key != "_at" for key in store.load_entry("launched", session_id)):
        return None
    saved = store.mutate_entry("edits", session_id, lambda kept: kept.update(early_at=max(edited, store.now())))
    return _EARLY if saved == "saved" else None


def still_running(hook_input: dict) -> bool:
    """Background work still in flight (hooks.md#stop-input) means the turn is paused, not done. Every entry
    counts, since Claude Code adds task types and passes an unknown one through as it is."""
    return any(isinstance(task, dict) for task in hook_input.get("background_tasks") or [])


def before_stop(hook_input: dict, settings: Settings) -> str | None:
    if hook_input.get("stop_hook_active") or settings.mode != "auto" or not settings.verify_gate \
            or still_running(hook_input):
        return None
    return unverified_edit(hook_input)
