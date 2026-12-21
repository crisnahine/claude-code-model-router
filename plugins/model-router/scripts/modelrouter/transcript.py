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
_RUNNER_NEVER = (r"Missing script|No rule to make target|Command \"[^\"\n]+\" not found|could not find `Cargo\.toml`"
                 r"|go\.mod file not found|This is not the tsc command")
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
    return (re.compile(_RUNNER_NEVER), [re.compile(pattern, re.M) for pattern in _NOT_FOUND],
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


def not_started(text: str) -> tuple[bool, list[str]]:
    """Whether a failed command's text is a runner's own not-found line, and the names its shell or interpreter couldn't find,
    `CD` for a `cd` that failed, `CMD_PATH` for cmd's missing-path line."""
    runner, finders, moves = _never()
    text = text[:65536]
    names = [name for finder in finders for name in finder.findall(text)]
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
                if runner or launcher(text) or (names or unknown) and not (ran and ran(block["tool_use_id"], names, text)):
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
WALK_LINES = 20000  # lines looked back through for a row's parent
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


_NESTED = (("from", _suffix(NESTED_FROM)), ("scoped", _suffix(NESTED_SCOPED)))


def listing_entries(attachment: object) -> dict[str, str] | None:
    """A skill listing row's line for each name it lists, by name, or None where its shape isn't one read here: a line
    starts `- name: ` in the order of `names`, and a description that holds a line break goes on in the lines after it."""
    content = attachment.get("content") if isinstance(attachment, dict) else None
    names = attachment.get("names") if isinstance(attachment, dict) else None
    if not isinstance(content, str) or not isinstance(names, list) or not names \
            or not all(isinstance(name, str) and name for name in names) or len(set(names)) != len(names):
        return None
    found: dict[str, str] = {}
    lines: list[str] = []
    at = 0  # the next name whose line is looked for
    for line in content.split("\n"):
        if at < len(names) and line.startswith(f"- {names[at]}: "):
            if lines:
                found[names[at - 1]] = "\n".join(lines)
            lines, at = [line], at + 1
        elif not lines:
            return None
        else:
            lines.append(line)
    if at != len(names):
        return None
    found[names[-1]] = "\n".join(lines)
    return found


def nested(entry: str | None, name: str) -> tuple[str, str] | None:
    """The folder, relative to the start folder, of a nested skill a listing line names, and the form of its suffix:
    "from" or "scoped". None where the line has no such suffix, or Claude Code cut it."""
    if not entry or entry.endswith("\u2026"):
        return None
    for form, pattern in _NESTED:
        found = pattern.search(entry)
        if found and (form == "from" or found.group("name") == name):
            return found.group("rel"), form
    return None


def since(path: str, began: float, most: int) -> tuple[list[str], int] | None:
    """The lines of a transcript, from the start of the file or of the last `most` bytes, and the bytes read; None where
    it can't be read, or where the part read may not hold every row written since `began`."""
    try:
        with open(os.path.expanduser(path), "rb") as fh:
            if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
                return None
            size = os.fstat(fh.fileno()).st_size
            fh.seek(max(0, size - most))
            raw = fh.read(most)
    except (OSError, ValueError):
        return None
    lines = raw.decode("utf-8", "replace").split("\n")
    if size > most:
        lines = lines[1:]  # the line the cut fell in
        first = next((at for line in lines if '"timestamp"' in line and (at := _written_at(_row(line))) is not None),
                     None)
        if first is None or first >= began:
            return None
    return lines, len(raw)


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


def turn_start(lines: list[str], at: int) -> float | None:
    """When the turn that wrote the row at `at` began, up its `parentUuid` chain in the same file: the time of the row
    above the assistant rows that made the call, or of the prompt where a prompt comes first, as an @-mention's does.
    None where the chain breaks or runs out."""
    row, seen = _row(lines[at]), False
    for _ in range(WALK_STEPS):
        parent = row.get("parentUuid") if row is not None else None
        if not isinstance(parent, str) or not parent:
            return None
        key, found = f'"{parent}"', None
        for i in range(at - 1, max(-1, at - 1 - WALK_LINES), -1):
            if key in lines[i]:
                above = _row(lines[i])
                if above is not None and above.get("uuid") == parent:
                    found = i, above
                    break
        if found is None:
            return None
        at, row = found
        assistant = row.get("type") == "assistant"
        if seen and not assistant or not seen and _typed(row):
            return _written_at(row)
        seen = seen or assistant
    return None


_kept_tail_and_rows: tuple = (None, None)


def rows(tail: str | None) -> Rows:
    """The rows of `tail`, kept for the next ask about the same text: one hook run asks about one tail many times."""
    global _kept_tail_and_rows
    kept = _kept_tail_and_rows
    if kept[1] is None or kept[0] is not tail:
        kept = _kept_tail_and_rows = (tail, Rows(tail))
    return kept[1]
