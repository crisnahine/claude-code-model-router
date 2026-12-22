"""The rows of a transcript's tail and what Claude Code writes in them: each line is parsed once, and only when something
asks for a row it may hold."""
from __future__ import annotations

import datetime as _dt
import functools
import os
import re
import stat
from typing import Callable, Iterator

from . import store

_UNREAD, _UNREADABLE = object(), object()


def time_of(text: str) -> float:
    return _dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


_EDITS = frozenset({"Edit", "Write", "NotebookEdit"})  # the tools hooks.json sends to `post-edit`


def _written_at(row) -> float | None:
    """When `row` was written, or None when it has no readable time."""
    try:
        return time_of(str(row.get("timestamp", "")))
    except (ValueError, AttributeError):
        return None


def _blocks(row) -> Iterator[dict]:
    """The dict blocks of the row's message content, none when it has no content list."""
    try:
        content = row["message"]["content"]
    except (KeyError, TypeError):
        return
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict):
            yield block


def _text(block: dict) -> str:
    """The text of a tool_result block."""
    text = block.get("content")
    if isinstance(text, list):
        text = "".join(str(part.get("text", "")) for part in text if isinstance(part, dict))
    return str(text or "")


def _moved(text: str) -> bool:
    """Whether a Bash result says Claude Code moved the command to the background, at its timeout or for a message: its last
    line, after what the command had printed, but for the line that says a `cd` in it doesn't hold."""
    *_, before, last = ["", *text.rstrip().rsplit("\n", 2)]
    text = (before if last.startswith("Session cwd remains ") else last)[:100]
    return text.startswith("Command was moved to the background (ID: ") or (
        text.startswith("Command did not complete within its ") and "s timeout and was moved to the background (ID: " in text)


# A runner that found nothing to run, whatever the check was: npm and yarn without the script, make without the target,
# cargo and go outside a project, `npx tsc` without typescript.
_RUNNER_NEVER = (r"^(?:[\w@/.:-]+: )?npm (?:error|ERR!) [Mm]issing script: |^[ \t\u2009]*(?:\[?ERR_PNPM_NO_SCRIPT\]?[ \t\u2009]+|\u00d7 )Missing script: "
                 r"|No rule to make target|Command \"[^\"\n]+\" not found|^[ \t]*(?:error: )?could not find `Cargo\.toml`"
                 r"|^(?:go: |level=error [^\n]*go: )go\.mod file not found|This is not the tsc command")
# A tool's own line for finding no project, no such script or no such program: a text the line holds, the words of the
# command it speaks for (none where the line names the word itself), and the line.
_NO_MODULE = r"^(?:pattern |level=error )[^\n]*directory prefix \S+ does not contain main module"
# Node's line for its own file, which has no list of the files that asked for it.
_NO_NODE_FILE = r"^node:internal/modules/[^\n]*\n(?:[^\n]*\n){0,4}?Error: Cannot find module '([^'\n]+)'\n(?!Require stack:)"
# Docker's line for no daemon, container or service, as all the text there is: `docker rm` prints one too, before a check that runs.
_DOCKER = ("docker", "docker-compose")
_NO_CONTAINER = (r"\A(?:Exit code \d+\n)?(?:(?:(?:time=|WARN\[|Unable to find image )[^\n]*|[ \t\r]*)\n)*"
                 r"(?:docker: |(?:ERROR: )?Cannot connect to the Docker daemon|failed to connect to the docker API|Error response from daemon: "
                 r"|unable to get image |no such service: |no configuration file provided|service \"[^\"\n]+\" is not running)[^\n]*"
                 r"(?:\n(?:[ \t\r]*|(?:Run|See) 'docker [^\n]*))*\Z")
_TOOL_LINES = (("Failed to spawn", (), r"^[ \t]*error: Failed to spawn: `([^`\n]+)`"),
               ("Command not found", (), r"^Command not found: ([^\s:]+)[ \t\r]*$"),  # poetry
               ("bundler: command not found", (), r"^bundler: command not found: ([^\s:]+)[ \t\r]*$"),
               ("a script named", (), r"^Usage Error: Couldn't find a script named \"([^\"\n]+)\""),  # yarn 2 and later
               ("Script not found", (), r"^error: Script not found \"([^\"\n]+)\""),  # bun
               ("package.json", ("npm",), r"^npm (?:error|ERR!) enoent [^\n]*package\.json"),
               ("could not determine", ("npx",), r"^npm (?:error|ERR!) could not determine executable to run"),
               ("Could not locate Gemfile", ("bundle",), r"^Could not locate Gemfile"),
               ("No Rakefile found", ("rake",), r"^No Rakefile found \(looking for: "),
               ("main module", ("go", "golangci-lint", "gotestsum", "staticcheck", "govulncheck"), _NO_MODULE),
               ("Package.swift", ("swift",), r"^error: Could not find Package\.swift in this directory"),
               ("No justfile", ("just",), r"^error: No justfile found"),
               # `just`, `task` and Gradle look every task up before they run one, so the tool itself is what did not start.
               ("Justfile does not contain", ("just",), r"^error: Justfile does not contain recipe"),
               ("task: ", ("task",), r"^task: (?:Task \"[^\"\n]+\" does not exist|No Taskfile found)"),
               ("not found in ", ("gradle", "gradlew"),
                r"^(?:Task(?: with path)? '[^'\n]+'|Cannot locate tasks that match '[^'\n]+' as task '[^'\n]+') not found in (?:root )?project"),
               ("there is no POM", ("mvn", "mvnw"), r"^\[ERROR\] The goal you specified requires a project to execute but there is no POM"),
               ("Don't know how to build task", (), r"^Don't know how to build task '([^'\n]+)'"),  # rake
               ("Task not found", (), r"^Task not found: (\S+)[ \t\r]*(?=\n(?:Available tasks:|\s*\Z)|\Z)"),  # deno
               ("(Mix) The task", (), r"^\*\* \(Mix\) The task \"([^\"\n]+)\" could not be found"),
               ("no such command", (), r"^error: no such command: `([^`\n]+)`"),  # cargo
               ("Could not find '", ("node",), r"\A\s*(?:Exit code \d+\n)?Could not find '[^'\n]+'[ \t\r]*(?:\n\s*)?\Z"),
               ("Cannot find module", (), _NO_NODE_FILE), 
               *((held, _DOCKER, _NO_CONTAINER) for held in ("ocker", "Error response from daemon", "service", "no configuration file")))
# Poetry's line where nothing the program under test prints follows it: that program may print the same words.
_POETRY_ENDS = r"^Command not found: [^\s:]+[ \t\r]*(?=\n\s*(?:(?:g?make|npm|error|Command not found)\b|\[?ELIFECYCLE\b|\Z)|\Z)"
# `make` with nothing to do for a goal, as when a folder has the goal's name.
_MAKE_IDLE = r"^g?make: (?:Nothing to be done for )?[`']([^'\n]+)'(?: is up to date)?\.[ \t\r]*$"
_COLOR = r"\x1b\[[0-9;]*m"
# What a package manager prints around a script: its header, its own lines, the exit code Claude Code or an `echo` adds.
_HEADER = r"(?:>|\$) \S"
_MANAGER_LINE = (r"npm (?:error|ERR!|warn|WARN|notice)(?![^ ])|\[?ELIFECYCLE\]?[ \t\u2009]|[-=]{3,}$"
                 r"|(?i:[\W_]*(?:exit(?:[ _]?(?:code|status))?|rc|status|done)(?![a-z])[\W_]*(?:\d+[\W_]*)?$)")
# The shell's own lines only: a utility's `cat: x: No such file or directory` says nothing of the check.
_SHELL_LINE = r"^(?:\S*(?:ba|z|da|k|)sh: |\(eval\):(?!cd:)(?:\w+:)?\d+: )?(?:(?:line )?\d+: )?(?:(?:source|\.|exec|eval|command|builtin): )?"
_NOT_FOUND = (_SHELL_LINE + r"([^\s:]+): (?:command not found|not found|No such file or directory|Permission denied|cannot execute[^\n]*)[ \t\r]*$",
              r"^(?:\S*sh: |\(eval\):(?!cd:)(?:\w+:)?\d+: )(?:command not found|no such file or directory|permission denied): (\S+)[ \t\r]*$",
              r"No module named '?([\w.]+)", r"can't open file '([^'\n]+)'",
              r"The term '([^'\n]+)' is not recognized", r"^'([^'\n]+)' is not recognized as an internal or external command",
              r"^make(?:\[\d+\])?: ([^\s:]+): (?:No such file or directory|Permission denied)[ \t\r]*$",
              # A wrapper that could not start its command: `xargs: x:`, `env: 'x':`, `nohup: failed to run command 'x':`, `ionice: failed to execute x:`.
              r"^(?:xargs|(?:\S*/)?env|nohup|nice|timeout|stdbuf|ionice|setsid|flock): (?:failed to (?:run command|execute) )?['\u2018]?([^\s:'\u2018\u2019]+)['\u2019]?: (?:No such file or directory|Permission denied)[ \t\r]*$",
              # A script whose shebang names a missing interpreter, named by the script: bash and sh `./x: /old/python: bad interpreter:`, zsh `./x: bad interpreter: /old/python:`.
              r"^(?:\S*(?:ba|z|da|k|)sh: )(?:(?:line )?\d+: )?(?:[^\s:]*/)?([^\s:/]+): [^\s:]+: bad interpreter: [^\n]*$",
              r"^(?:\S*sh:\d+: |\(eval\):(?!cd:)(?:\w+:)?\d+: )(?:[^\s:]*/)?([^\s:/]+): bad interpreter: [^\n]*$",
              # A version manager's shim: `pyenv: pytest: command not found`.
              r"^(?:\S*/)?\w*env: ([^\s:]+): command not found[ \t\r]*$")
# A line of a launcher: `env` that found no interpreter, a version manager's shim, a script whose shebang names a missing interpreter (read
# by its presence, since a CRLF script breaks the name), asdf's, mise's and Volta's shim lines. Each says that the command, or a script under it, did not start.
_LAUNCHER = (r"^[ \t]*(?:\S*/)?env: [^\n]*(?:No such file or directory|Permission denied)",
             r"^[ \t]*(?:\S*/)?\w*env: [^\n]*: command not found",
             r"^[ \t]*\w*env: version [^\n]* is not installed \(set by ",
             r"^[ \t]*(?:\S*sh:(?:\d+:)? |\(eval\):(?:\w+:)?\d+: )[^\n]*bad interpreter: ",
             r"^[ \t]*No (?:preset version installed|version is set) for command \S",
             r"^[ \t]*(?:mise ERROR )?(?:No version is set|Tools? not installed) for shim: \S",
             r"^[ \t]*Volta error: Could not find executable \"")


# A failed `cd`, `pushd` or `popd`, by the shell's own line whatever its reason: bash, dash, zsh and PowerShell. The command it joins is found by the `cd` word, not
# by its target, which a quote, a variable or an argument of a `-c` string hides.
_CD_FAILED = (r"^(?:\S*(?:ba|z|da|k|)sh: )?(?:(?:line )?\d+: )?(?:cd|pushd|popd): ",
              r"^(?:\(eval\)|\S*(?:ba|z|da|k|)sh):(?:cd|pushd|popd):\d+: ",
              r"^(?:Set-Location|Push-Location|Pop-Location|cd|chdir|sl|pushd|popd)[ \t]*:[ \t]*\S")
CD = "cd"  # in the names `not_started` gives, for a failed `cd`
# cmd's line for a `cd`, `chdir` or `pushd` to a missing folder, and for a program started from one (Windows error 3).
_CMD_PATH = r"^The system cannot find the path specified\.[ \t\r]*$"
CMD_PATH = "cmd-path"  # in the names `not_started` gives, for that line
# What a failed move's line names as its target: bash `cd: api: No such file or directory`, dash `cd: can't cd to api`, zsh `cd:1: no such file or directory: api`.
_MOVE_TARGETS = (r"^(?:\S*(?:ba|z|da|k|)sh: )?(?:(?:line )?\d+: )?(?:cd|pushd): (?:can't cd to ([^\s:][^\n]*)|([^\s:][^:\n]*): [A-Z][^\n]*)$",
                 r"^(?:\(eval\)|\S*(?:ba|z|da|k|)sh):(?:cd|pushd):\d+: (?:no such file or directory|not a directory|permission denied): ([^\s:][^\n]*)$")
# Claude Code cuts a long Bash result: its middle with a notice line, all but a preview when the output is saved to a file,
# or all but the end of what a command it moved to the background had printed, under a line that says so. On a full
# disk it says the output may be cut short, with the volume's path in the middle of that line.
_CUT = (r"^(?:(?:\.\.\. \[\d+ characters truncated\] \.\.\.|\[\u2026 earlier output omitted; full output: [^\n]*\])[ \t\r]*$"
        r"|Disk (?:full|quota used up): [^\n]*this command's output may be cut short)")
_SAVED = r"^<persisted-output>"
_SAVED_END = "</persisted-output>"
# A runner that stopped on its own command not starting (127) or not running (126): the shell's exit code for it, or the runner's own line.
_RUNNER_ENDED = (r"\A\s*Exit code 12[67]\b", r"(?:Command failed with exit code|failed on line \d+ with exit code) 12[67]\b",
                 r"^make(?:\[\d+\])?: \*\*\* \[[^\]\n]*\] Error 12[67][ \t\r]*$",
                 # PowerShell and cmd say so whatever the exit code.
                 r"The term '[^'\n]+' is not recognized", r"^'[^'\n]+' is not recognized as an internal or external command")
# `make` gives `Error 1` for a recipe it could not start itself, after its own line for that.
_MAKE_NOT_STARTED = (r"^make(?:\[\d+\])?: [^\s:]+: (?:No such file or directory|Permission denied)[ \t\r]*$",
                     r"^make(?:\[\d+\])?: \*\*\* \[[^\]\n]*\] Error 1[ \t\r]*$")


@functools.lru_cache(maxsize=None)
def _never() -> tuple:
    return (re.compile(_RUNNER_NEVER, re.M), [re.compile(pattern, re.M) for pattern in _NOT_FOUND],
            [re.compile(pattern, re.M | re.I) for pattern in _CD_FAILED])


@functools.lru_cache(maxsize=None)
def _cut() -> tuple:
    return re.compile(_CUT, re.M), re.compile(_SAVED, re.M)


@functools.lru_cache(maxsize=None)
def _launchers() -> list:
    return [re.compile(pattern, re.M) for pattern in _LAUNCHER]


def launcher(text: str) -> bool:
    """Whether the text holds a line of a launcher that did not start something, whatever the exit code."""
    text = text[:65536]
    return any(pattern.search(text) for pattern in _launchers())


def cut(text: str) -> bool:
    """Whether Claude Code cut the result, or it is longer than the part read here, so a line of it may be unseen."""
    notice, saved = _cut()
    if len(text) > 65536 or notice.search(text):
        return True
    opened = saved.search(text)
    return bool(opened) and text.find(_SAVED_END, opened.end()) >= 0


@functools.lru_cache(maxsize=None)
def _cmd_path() -> re.Pattern:
    return re.compile(_CMD_PATH, re.M)


@functools.lru_cache(maxsize=None)
def _targets() -> list:
    return [re.compile(pattern, re.M | re.I) for pattern in _MOVE_TARGETS]


@functools.lru_cache(maxsize=None)
def _ended() -> tuple:
    return [re.compile(pattern, re.M) for pattern in _RUNNER_ENDED], [re.compile(pattern, re.M) for pattern in _MAKE_NOT_STARTED]


def _plain(text: str) -> str:
    """The part of a result read here, without its color codes, which can stand before a line's first word."""
    text = text[:65536]
    return re.sub(_COLOR, "", text) if "\x1b" in text else text


def tool_lines(text: str) -> list[str]:
    """The words of the command that a tool's own lines say did not start: the script or program it could not find, or the
    tool itself where it found no project."""
    text, found = _plain(text), []
    for held, words, line in _TOOL_LINES:
        if held in text:
            names = re.findall(line, text, re.M)
            found += words if words and names else names
    return found


def own_line(text: str) -> bool:
    """Whether the text holds a tool's own line that the program under test can't have printed."""
    names = tool_lines(text)
    if "Command not found: " not in text or re.search(_POETRY_ENDS, _plain(text), re.M):
        return bool(names)
    return len(names) > len(re.findall(r"^Command not found: [^\s:]+[ \t\r]*$", _plain(text), re.M))


def idle_goals(text: str) -> list[str]:
    """The goals `make` had nothing to do for."""
    return re.findall(_MAKE_IDLE, _plain(text), re.M) if "make: " in text else []


def only_headers(text: str) -> bool:
    """Whether a package manager's header and its own lines are all the text holds, up to the shell's line that the script's
    tool is missing, so a runner printed nothing."""
    header = missing = False
    for line in _plain(text).splitlines() if re.search(r"^(?:>|\$) ", text, re.M) else ():
        line = line.strip()
        if re.match(_HEADER, line):
            header, missing = True, False
        elif line and re.search(_NOT_FOUND[0], line):
            missing = True
        elif line and not re.match(_MANAGER_LINE, line):
            return False
    return header and missing


def not_started(text: str) -> tuple[bool, list[str]]:
    """Whether a failed command's text is a runner's own not-found line, and the names its shell, interpreter or tool couldn't
    find, `CD` for a `cd` that failed, `CMD_PATH` for cmd's missing-path line."""
    runner, finders, moves = _never()
    text = _plain(text)
    names = [name for finder in finders for name in finder.findall(text)] + tool_lines(text)
    return bool(runner.search(text)), names + [CD] * any(move.search(text) for move in moves) + [CMD_PATH] * bool(_cmd_path().search(text))


def move_targets(text: str) -> list[str] | None:
    """The folder each failed `cd` or `pushd` line of the text names, or None when a line of a failed move names none
    (`too many arguments`, `HOME not set`), its form is not one read here, or the result was cut, so a line may be missing."""
    if cut(text):
        return None
    moves, targets = _never()[2], _targets()
    found = []
    for line in text[:65536].splitlines():
        if any(move.search(line) for move in moves):
            named = next((g for pattern in targets if (m := pattern.match(line)) for g in m.groups() if g), None)
            if not named:
                return None
            found.append(named.rstrip(" \t\r"))  # cut here: a lazy group before trailing blanks is quadratic
    return found


def runner_ended(text: str) -> bool:
    """Whether the text shows a command that did not start: exit code 126 or 127, a failed line of `make`, or a not-recognized
    line of PowerShell or cmd."""
    ended, make = _ended()
    text = text[:65536]
    return any(pattern.search(text) for pattern in ended) or all(pattern.search(text) for pattern in make)


class Rows:
    """The rows of one transcript tail, each line parsed at most once and only when a lookup's markers match it."""

    def __init__(self, tail: str | None):
        self._tail = tail or ""
        self._parsed: dict[int, object] = {}

    @functools.cached_property
    def _lines(self) -> list[str]:
        return self._tail.split("\n")

    def _rows_holding(self, *markers: str, without: tuple = ()) -> Iterator[tuple[str, object]]:
        """Each readable row whose line holds every marker and none of `without`; the substring test runs first, since
        parsing every row of a 4 MiB tail costs milliseconds."""
        for n, line in enumerate(self._lines):
            if any(marker not in line for marker in markers) or any(marker in line for marker in without):
                continue
            row = self._parsed.get(n, _UNREAD)
            if row is _UNREAD:
                try:
                    row = store.loads(line)
                except ValueError:
                    row = _UNREADABLE
                self._parsed[n] = row
            if row is not _UNREADABLE:
                yield line, row

    def tool_uses(self, marker: str) -> Iterator[tuple[dict, dict]]:
        """`(row, block)` for each tool_use block, in rows holding `marker`."""
        for _, row in self._rows_holding('"tool_use"', marker):
            for block in _blocks(row):
                if block.get("type") == "tool_use":
                    yield row, block

    def stamped(self, marker: str) -> Iterator[tuple[float, dict]]:
        """Each tool_use block with the time of its row, skipping rows with no readable time."""
        for row, block in self.tool_uses(marker):
            at = _written_at(row)
            if at is not None:
                yield at, block

    def messages(self, calls: set) -> dict:
        """The id of the assistant message that holds each of these calls, for those whose row is written."""
        found = {}
        for call in calls:
            for row, block in self.tool_uses(f'"{call}"'):
                message = row.get("message", {}).get("id") if isinstance(row.get("message"), dict) else None
                if block.get("id") == call and isinstance(message, str) and message:
                    found[call] = message
        return found

    def ended(self, calls) -> dict:
        """When the result of each of these calls was written, for those with a result."""
        ended = {}
        for _, row in self._rows_holding('"tool_result"') if calls else ():
            at = _written_at(row)
            if at is None:
                continue
            for block in _blocks(row):
                if isinstance(block.get("tool_use_id"), str) and block["tool_use_id"] in calls:
                    ended[block["tool_use_id"]] = at
        return ended

    def before_edit(self, calls: set, made: float, slack: float) -> set:
        """The calls among `calls` whose result was written before the call of the edit recorded at `made`, which none of them
        shares a message with. That call is the newest edit here whose result came no earlier than `slack` seconds before
        `made`; with none, another agent made the edit, and `made` stands for it."""
        edits, messages = {}, {}
        for row, block in self.tool_uses('"tool_use"'):
            call, at, message = block.get("id"), _written_at(row), row.get("message")
            if isinstance(call, str) and at is not None:
                if block.get("name") in _EDITS and at <= made:
                    edits[call] = at
                if call in calls or call in edits:
                    messages[call] = message.get("id")
        ended = self.ended({*calls, *edits})
        edit = max((call for call in edits if ended.get(call, made) >= made - slack), key=edits.get, default=None)
        return {call for call in calls if ended.get(call, made) < edits.get(edit, made)
                and not (messages.get(call) and messages.get(call) == messages.get(edit))}

    def refused(self, ids: set, ran: Callable[[str, list[str], str], bool] | None = None,
                charge: Callable[[int], bool] | None = None) -> set:
        """The calls among `ids` whose result is an error other than a non-zero exit: refused, denied by a hook or auto
        mode, or never started. A call whose text shows its tool never started counts too, whether its result is an error
        or not (`| tail` and `|| true` hide the exit code): a runner's own line, a launcher's line (`env: node:`, a shim, a bad interpreter), or a program or script the shell
        couldn't find, unless `ran(call, names, text)` says a check had run past the names in the command. A launcher's line counts whatever
        `ran` says. Once `charge(0)` says the time is up, each result left counts as refused."""
        found = set()
        for _, row in self._rows_holding('"tool_result"') if ids - {None} else ():
            for block in _blocks(row):
                if not isinstance(block.get("tool_use_id"), str) or block["tool_use_id"] not in ids:
                    continue
                if charge is not None and not charge(0):
                    found.add(block["tool_use_id"])
                    continue
                text = _text(block)
                # Bash reports a command that ran and failed as "Exit code N".
                if block.get("is_error") is True and not text.startswith("Exit code "):
                    found.add(block["tool_use_id"])
                    continue
                runner, names = not_started(text)
                unknown = ran is not None and not names and runner_ended(text)  # a command that did not start, by no line read here
                if runner or launcher(text) or (names or unknown or idle_goals(text)) and not (ran and ran(block["tool_use_id"], names, text)):
                    found.add(block["tool_use_id"])
        return found

    def moved(self, ids: set) -> set:
        """The calls among `ids` that Claude Code moved to the background: the command goes on running after its result."""
        found = set()
        for _, row in self._rows_holding('"tool_result"', "moved to the background") if ids - {None} else ():
            for block in _blocks(row):
                if (isinstance(block.get("tool_use_id"), str) and block["tool_use_id"] in ids
                        and _moved(_text(block))):
                    found.add(block["tool_use_id"])
        return found

    def notified(self, calls: set) -> dict:
        """When Claude Code told the agent each of these background calls had ended."""
        ended: dict = {}
        # A tool row can quote a notice, and only Claude Code's own row is one.
        for line, row in self._rows_holding("<task-notification>", without=('"tool_use"', '"tool_result"')) if calls else ():
            at = _written_at(row)
            if at is None:
                continue
            for call in calls:
                if f"<tool-use-id>{call}</tool-use-id>" in line:
                    ended.setdefault(call, at)
        return ended

    def models(self) -> list[str]:
        """The model each try of the agent asked for, in order: its API request rows, or its reply rows where it has no
        request rows."""
        asked, answered = self._named()
        return asked or answered

    def replied(self) -> list[str]:
        """The model each reply row names, which can be another than the one its request named."""
        return self._named()[1]

    def _named(self) -> tuple[list[str], list[str]]:
        asked, answered = [], []
        for _, row in self._rows_holding('"model"'):
            kind = row.get("type") if isinstance(row, dict) else None
            body = row.get("params" if kind == "api-request" else "message") if kind in ("api-request", "assistant") else None
            model = body.get("model") if isinstance(body, dict) else None
            if isinstance(model, str) and model:
                (asked if kind == "api-request" else answered).append(model)
        return asked, answered

    def briefed(self) -> list[float]:
        """When the main conversation sent the agent a message after its brief: a resume, or one while it runs."""
        told = []
        for _, row in self._rows_holding('"coordinator"'):
            try:
                kinds = (row.get("origin", {}).get("kind"), row.get("attachment", {}).get("origin", {}).get("kind"))
            except AttributeError:  # an origin or attachment that is not a dict skips the row
                continue
            at = _written_at(row) if "coordinator" in kinds else None
            if at is not None:
                told.append(at)
        return told


# What Claude Code puts after a nested skill's description in a skill listing row (measured on 2.1.351 and 2.1.352): the
# `from` form, and the `scoped to` form a `folder:name` line takes beside a start skill of the bare name.
NESTED_FROM = " (from {rel}/.claude/skills \u2014 applies when working on files under {rel}/)"
NESTED_SCOPED = (' (scoped to {rel}/ \u2014 use this instead of the unscoped "{name}" skill when the files being changed are '
                 "under {rel}/)")
WALK_STEPS = 1000  # rows walked up from a skill's load row


def _suffix(template: str) -> re.Pattern:
    pattern, rel = "", False
    for piece in re.split(r"(\{rel\}|\{name\})", template):
        if piece == "{rel}":
            pattern += "(?P=rel)" if rel else "(?P<rel>[^\n]+?)"
            rel = True
        else:
            pattern += '(?P<name>[^\n"]*)' if piece == "{name}" else re.escape(piece)
    return re.compile(pattern + r"\Z")


@functools.lru_cache(maxsize=None)
def _nested_forms() -> tuple[tuple[str, re.Pattern], ...]:
    return ("from", _suffix(NESTED_FROM)), ("scoped", _suffix(NESTED_SCOPED))


def _opens(line: str, name: str) -> str | None:
    """How `line` opens the entry of `name`: "plain" for `- name: text`, "other" for `- name` alone or with ` (alias)`
    and maybe `: text` after it (measured on 2.1.351 and 2.1.352), else None."""
    if not line.startswith(f"- {name}"):
        return None
    rest = line[len(name) + 2:]
    if rest.startswith(": "):
        return "plain"
    if rest.startswith(" (") and ")" in rest:
        rest = rest[rest.index(")") + 1:]
    elif rest:
        return None
    return "other" if not rest or rest.startswith(": ") else None


# The lines a row of skills MCP servers serve opens and ends with.
MCP_OPENS, MCP_ENDS = "The skills below are served by MCP servers.", "End of the skills that MCP servers serve."


def listing_entries(attachment: object) -> dict[str, str | None] | None:
    """A skill listing row's line for each name it lists, by name, or None where its shape isn't one read here. Each
    entry opens with `- name` in the order of `names`, and a description that holds a line break goes on in the lines
    after it. Only a `- name: text` entry gives its line; one with an alias, or a bare name past the listing budget,
    gives None. A row of skills MCP servers serve is read past the lines it opens and ends with."""
    content = attachment.get("content") if isinstance(attachment, dict) else None
    names = attachment.get("names") if isinstance(attachment, dict) else None
    if not isinstance(content, str) or not isinstance(names, list) or not names \
            or not all(isinstance(name, str) and name for name in names) or len(set(names)) != len(names):
        return None
    found: dict[str, str | None] = {}
    lines: list[str] = []
    plain = False
    at = 0  # the next name whose line is looked for
    rows = content.split("\n")
    if rows[0].startswith(MCP_OPENS):
        rows = rows[1:-1] if rows[-1].startswith(MCP_ENDS) else rows[1:]
    for line in rows:
        shape = _opens(line, names[at]) if at < len(names) else None
        if shape is not None:
            if lines:
                found[names[at - 1]] = "\n".join(lines) if plain else None
            lines, plain, at = [line], shape == "plain", at + 1
        elif not lines:
            return None
        else:
            lines.append(line)
    if at != len(names):
        return None
    found[names[-1]] = "\n".join(lines) if plain else None
    return found


def nested(entry: str | None, name: str) -> tuple[str, str] | None:
    """The folder, relative to the start folder, of a nested skill a listing line names, and the form of its suffix:
    "from" or "scoped". None where the line has no such suffix, or Claude Code cut it."""
    if not entry or entry.endswith("\u2026"):
        return None
    for form, pattern in _nested_forms():
        found = pattern.search(entry)
        if found and (form == "from" or found.group("name") == name):
            return found.group("rel"), form
    return None


MARKS = {"listing": b'"skill_listing"', "load": b'"dynamic_skill"'}
WALK_BYTES = 32 << 20  # bytes searched back for one row's parent


class Marked:
    """A transcript file from where the rows of a process may begin (`low`). Where each line that holds a marker of
    MARKS starts is searched for one kind when first asked, from where `kept`, an earlier hook's search of the same
    file, left off. Rows are read from the file as they are asked for."""

    def __init__(self, view: bytes | mmap.mmap, size: int, low: int, kept: dict) -> None:
        self.view, self.size, self.low, self.kept = view, size, low, kept
        self.searched = 0  # bytes this hook searched in the file
        self._found: dict[str, list[int]] = {}

    def rows(self, kind: str) -> list[int]:
        found = self._found.get(kind)
        if found is None:
            found = self._found[kind] = self._search(kind)
        return found

    def _search(self, kind: str) -> list[int]:
        state = self.kept["kinds"].setdefault(kind, {})
        end, found = state.get("end"), state.get("rows")
        if not (isinstance(end, int) and self.low <= end <= self.size and isinstance(found, list)
                and all(isinstance(at, int) for at in found) and _ends(self.view, self.low, end) == state.get("tail")):
            end, found = self.low, []
        stop = self.view.rfind(b"\n", end, self.size) + 1 if self.size else 0
        if stop > end:
            chunk = bytes(self.view[end:stop])  # a plain copy is searched faster than the mapped file
            self.searched += len(chunk)
            mark, hit = MARKS[kind], chunk.find(MARKS[kind])
            while hit != -1:
                begin = end + chunk.rfind(b"\n", 0, hit) + 1
                if not found or found[-1] != begin:
                    found.append(begin)
                hit = chunk.find(mark, hit + 1)
            end = stop
        state.clear()
        state.update(end=end, rows=found, tail=_ends(self.view, self.low, end))
        return list(found)

    def line(self, start: int) -> str:
        end = self.view.find(b"\n", start, self.size)
        return bytes(self.view[start:self.size if end == -1 else end]).decode("utf-8", "replace")

    def turn_start(self, start: int) -> float | None:
        """When the turn that wrote the row at `start` began, up its `parentUuid` chain in this file: the time of the row
        above the assistant rows that made the call, or of the prompt where a prompt comes first, as an @-mention's
        does. None where the chain breaks or runs out."""
        row, seen = _row(self.line(start)), False
        for _ in range(WALK_STEPS):
            found = self._parent(start, row)
            if found is None:
                return None
            start, row = found
            assistant = row.get("type") == "assistant"
            if seen and not assistant or not seen and _typed(row):
                return _written_at(row)
            seen = seen or assistant
        return None

    def result_time(self, start: int) -> float | None:
        """The time of the tool result row the row at `start` follows, past the rows Claude Code adds after a result;
        None where another row comes first or the chain breaks."""
        row = _row(self.line(start))
        for _ in range(WALK_STEPS):
            found = self._parent(start, row)
            if found is None:
                return None
            start, row = found
            if row.get("type") != "attachment":
                results = row.get("type") == "user" and any(block.get("type") == "tool_result" for block in _blocks(row))
                return _written_at(row) if results else None
        return None

    def _parent(self, start: int, row: dict | None) -> tuple[int, dict] | None:
        """The row `row`, which starts at `start`, names as its parent, searched for back from it, and where it starts."""
        parent = row.get("parentUuid") if row is not None else None
        if not isinstance(parent, str) or not parent:
            return None
        key, high = f'"{parent}"'.encode("utf-8", "replace"), start
        floor = max(0, start - WALK_BYTES)
        while (hit := self.view.rfind(key, floor, high)) != -1:
            begin = self.view.rfind(b"\n", 0, hit) + 1
            above = _row(self.line(begin))
            if above is not None and above.get("uuid") == parent:
                return begin, above
            high = begin
        return None


def marked(path: str, began: float, most: int, kept: dict) -> Marked | None:
    """The transcript at `path`, to be searched for its marker lines; None where it can't be read, or where the window
    searched, the last `most` bytes, may not hold every row written since `began`. `kept` is what an earlier hook of the
    process found in the file, updated in place as each kind is searched."""
    try:
        fd = os.open(os.path.expanduser(path), os.O_RDONLY)
    except (OSError, ValueError):
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return None
        size = info.st_size
        import mmap
        view = mmap.mmap(fd, size, access=mmap.ACCESS_READ) if size else b""
    except (OSError, ValueError):
        return None
    finally:
        os.close(fd)
    low = kept.get("low")
    if not (kept.get("file") == [info.st_dev, info.st_ino] and isinstance(low, int) and 0 <= low <= size
            and size - low <= most and isinstance(kept.get("kinds"), dict) and _ends(view, 0, low) == kept.get("head")):
        low = max(0, size - most)
        if low:
            first = view.find(b"\n", low, size)
            if first == -1:
                return None
            low = first + 1  # the line the cut fell in
            at = None
            while at is None and low < size:
                stop = view.find(b"\n", low, size)
                stop = size if stop == -1 else stop
                text = bytes(view[low:stop])
                at = _written_at(_row(text.decode("utf-8", "replace"))) if b'"timestamp"' in text else None
                if at is None:
                    low = stop + 1
            if at is None or at >= began:
                return None
        kept.clear()
        kept.update({"file": [info.st_dev, info.st_ino], "low": low, "head": _ends(view, 0, low), "kinds": {}})
    return Marked(view, size, low, kept)


def _ends(view: mmap.mmap | bytes, low: int, end: int) -> str:
    """A digest of the bytes before `end`, so a file written anew is told apart with none of its text kept."""
    return store.sha256(bytes(view[max(low, end - 64):end]))[:32]


def _row(line: str) -> dict | None:
    try:
        row = store.loads(line)
    except ValueError:
        return None
    return row if isinstance(row, dict) else None


def stamped(line: str) -> tuple[dict, float] | None:
    """The row on the line and its time, where it has both."""
    row = _row(line)
    at = None if row is None else _written_at(row)
    return None if at is None else (row, at)


def _typed(row: dict) -> bool:
    """A prompt row: a user row that is no tool result and nothing Claude Code added."""
    return row.get("type") == "user" and not row.get("isMeta") and not row.get("isCompactSummary") \
        and "toolUseResult" not in row and not any(block.get("type") == "tool_result" for block in _blocks(row))


_kept_tail_and_rows: tuple = (None, None)


def rows(tail: str | None) -> Rows:
    """The rows of `tail`, kept for the next ask about the same text: one hook run asks about one tail many times."""
    global _kept_tail_and_rows
    kept = _kept_tail_and_rows
    if kept[1] is None or kept[0] is not tail:
        kept = _kept_tail_and_rows = (tail, Rows(tail))
    return kept[1]
