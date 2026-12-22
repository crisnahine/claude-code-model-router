"""Find an agent's definition, wherever it comes from: the project, the user's own
agents, this plugin, another installed plugin, or Claude Code's built-ins."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable
from itertools import islice
from pathlib import Path

from . import config as cfg
from . import launch, store

# Built-ins that run on the conversation's model unless a call says otherwise.
BUILTIN = ("general-purpose", "Explore", "Plan", "claude")
# Built-ins Claude Code makes for search, with Bash but no Edit, Write or NotebookEdit: they run at lookup.
READ_ONLY_BUILTINS = ("Explore", "Plan")
# The tools that change files or run commands: an agent with none of them can only read.
CHANGES = frozenset(("Edit", "Write", "NotebookEdit", "Bash", "PowerShell", "Monitor"))
HEAD_CHARS = 6000
HEAD_BYTES = 4 * HEAD_CHARS  # how much of an agent file is read
PROJECT_FILES = 500  # the .md files read in one project agents folder
# What one hook run may spend reading project agent files, which a repository can make slow to parse; a normal agents
# folder reads in a few milliseconds. Past either limit the lookup answers with the stand-in, so the hook never times out.
SCAN_BYTES = 4_000_000
SCAN_SECONDS = 2.0


class _Budget:
    def __init__(self) -> None:
        self.left, self.until = SCAN_BYTES, None
        # Each project agents folder read so far, read once: its agents, whether it holds anything unread, and its files
        # and the folders the walk entered.
        self.folders: dict[str, tuple[list[tuple[Path, dict]], bool, list[Path]]] = {}
        self.indexes: dict[tuple, _Index] = {}  # each other agents folder or plugin read so far, read once
        self.plugins: dict[str, tuple[list[Path], list[Path]]] = {}  # each plugin's install folders and listed agents

    def start(self) -> None:
        if self.until is None:
            self.until = time.monotonic() + SCAN_SECONDS

    def take(self, path: Path) -> bool:
        """Charges the file's head to the budget; False once the bytes or the time are spent."""
        self.start()
        try:
            self.left -= min(path.stat().st_size, HEAD_BYTES)
        except OSError:
            self.left -= HEAD_BYTES
        return self.left >= 0 and time.monotonic() <= self.until


_run: _Budget | None = None  # the hook run's, shared by every lookup it makes; None outside one


def begin_run() -> None:
    global _run
    _run = _Budget()
    cfg.walks, cfg.memo = {}, {}


def end_run() -> None:
    global _run
    _run = None
    cfg.walks = cfg.memo = None


_KEYED: dict[tuple[str, str], re.Pattern] = {}


def _keyed(pattern: str, key: str) -> re.Pattern:
    """`pattern` with `key` in it, compiled once."""
    found = _KEYED.get((pattern, key))
    if found is None:
        found = _KEYED[pattern, key] = re.compile(pattern % re.escape(key), re.M)
    return found


def _field(block: str, name: str) -> str | None:
    """A plain or quoted scalar on the key's own line, or None when it is empty, a quote is left open or it has an escape."""
    found = _keyed(r"^%s:(.*)$", name).search(block)
    value = _uncomment(found.group(1)) if found else ""
    if value[:1] in tuple("|>&*!{[?"):  # a block scalar, anchor, alias, tag, flow value or complex key
        return None
    if value[:1] in ("'", '"'):
        if len(value) < 2 or value[-1] != value[0]:
            return None
        inner = value[1:-1]
        # YAML's '' and \ escapes are not decoded here, so the value is unknown rather than wrong.
        if value[0] in inner or "\\" in inner:
            return None
        value = inner
    return value or None


class _Lazy:
    """A pattern compiled on first use, which then takes the place of its module name: a hook that reads no agent or
    skill file never pays to compile the reader's patterns."""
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


# A tool entry as sub-agents.md writes them: Read, Bash(git status), mcp__github__*, Agent(worker, researcher).
_TOOL = _Lazy(r"[A-Za-z_*][\w*.-]*(?:\(.*\))?")
_DASH = _Lazy(r"-(?:\s|$)")
_NOT_TEXT = _Lazy(r"(?i)null|~|true|false|yes|no|on|off|[-+.\d]+")  # scalars YAML reads as no string
# A plain value Claude Code's YAML reads as no string: null, a boolean or a number, in the spellings 2.1.351 and 2.1.352
# were measured to take; `nUll`, `yes`, `0X1F` and `1_000` are text.
_NO_STRING = _Lazy(r"|null|Null|NULL|~|true|True|TRUE|false|False|FALSE|[-+]?(?:[0-9]+|0o[0-7]+)|0x[0-9a-fA-F]+"
                   r"|[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)")
_SIGNED = _Lazy(r"[-+](?:0x[0-9a-fA-F]+|\.(?:nan|NaN|NAN))")  # number spellings not measured


def _uncomment(text: str) -> str:
    """`text` without a YAML comment: a # at the start or after a blank, outside quotes."""
    if "#" not in text:
        return text.strip()
    quote = None
    for i, c in enumerate(text):
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i].strip()
    return text.strip()


def _split(text: str) -> list[str] | None:
    """Comma-separated entries, a comma inside quotes or parentheses kept; None at a nested list or map."""
    items, current, depth, quote = [], "", 0, None
    for c in text:
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c in "[]{}":
            return None
        elif c in "()":
            depth += 1 if c == "(" else -1
        elif c == "," and depth == 0:
            items.append(current)
            current = ""
            continue
        current += c
    return [*items, current]


def _below(lines: list[str]) -> list[str]:
    """The lines under a key, comments dropped, up to the next key."""
    found = []
    for line in lines:
        if line[:1] not in ("", " ", "\t", "-", "#") and not line[0].isspace():
            break
        text = _uncomment(line)
        if text and line[:1] not in (" ", "\t", "-"):
            break
        if text:
            found.append(text)
    return found


def _tools(entries: list[str] | None) -> list[str] | None:
    """The entries unquoted, when there are some and each is a tool's name; else None."""
    items = [i for i in (e.strip().strip("'\"").strip() for e in entries or ()) if i]
    return items if items and all(_TOOL.fullmatch(i) for i in items) else None


def _list(block: str, name: str) -> list[str] | None:
    """A comma list, a [flow] list or `- item` lines as YAML reads them; None when absent, empty or unsure, so read_only
    takes the safe side: every tool for `tools`, none removed for `disallowedTools`."""
    found = _keyed(r"^%s:(?:[ \t]|\r*$)", name).search(block)
    if found is None:
        return None
    lines = block[found.start():].split("\n")  # a CR left at a line's end is stripped with the blanks
    value, following = _uncomment(lines[0][len(name) + 1:]), lines[1:]
    below = _below(following)
    if not value:
        if below and all(_DASH.match(line) for line in below):
            return _tools([line[1:] for line in below])
        value, following, below = " ".join(below), [], []  # a flow list or a scalar indented under the key
    if value.startswith("["):
        for line in following:  # the closing bracket can be lines below, even at a line's start
            if "]" in value:
                break
            value += " " + _uncomment(line)
        inner, close, after = value[1:].partition("]")
        return _tools(_split(inner)) if close and not after else None
    # Null or another non-string, a scalar over several lines, a block scalar, an anchor or alias, a tag, a map.
    quoted = value[:1] in ("'", '"')
    if (not value or below or value[0] in "|>&*!{?" or _NOT_TEXT.fullmatch(value)
            or (quoted and (len(value) < 2 or value[-1] != value[0]))):
        return None
    return _tools(_split(value[1:-1] if quoted else value))


def read_only(definition: dict) -> bool:
    """Whether the agent can change nothing: its tools hold none of CHANGES, or its disallowedTools remove them; a scoped
    entry counts as the whole tool. A `memory` field adds Write and Edit, which reach outside the memory folder too."""
    if definition.get("source") == "builtin":
        return definition.get("name") in READ_ONLY_BUILTINS
    tools = definition.get("tools")
    names = None if tools is None else {t.split("(")[0].strip() for t in tools}
    can = CHANGES if names is None or "*" in names else CHANGES & names | ({"Write", "Edit"} if definition.get("memory") else set())
    return not (can - {t.split("(")[0].strip() for t in definition.get("disallowed") or ()})


# JavaScript's \s, which Claude Code reads the opener with, takes U+FEFF and Python's does not.
_OPEN = _Lazy(r"---(?:[^\S\n]|\ufeff)*(?:\n|$)")


def frontmatter(head: str) -> str | None:
    """What lies between the opener and the first `---` after it, mid-line too, where Claude Code closes the frontmatter
    of an agent or a skill file; None with no opener or no close."""
    opener = _OPEN.match(head)
    close = head.find("---", opener.end()) if opener else -1
    return head[opener.end():close] if close >= 0 else None


# Line breaks a YAML reader may split on that this reader doesn't (a CR alone, NEL, the Unicode line and paragraph
# separators), and spaces and controls that JavaScript's trim or YAML treat otherwise than Python's strip.
_ODD = _Lazy("[\x85\u2028\u2029\x0b\x0c\x1c-\x1f\xa0\u1680\u2000-\u200a\u202f\u205f\u3000\ufeff]")
_LONE_CR = _Lazy("\r(?!\n|\\Z)")
_KEYLINE = _Lazy(r"[A-Za-z_][\w-]*:(?:[ \t]|$)")
_QUOTED = _Lazy(r"\"[^\"]*\"|'[^']*'")


def _odd(text: str) -> bool:
    return bool(_ODD.search(text) or "\r" in text and _LONE_CR.search(text))


def _odd_shape(text: str) -> bool:
    """Whether the frontmatter has a line break this reader doesn't split on or a space it doesn't read, a top-level
    line that is not `key: value`, a `- item`, a comment or part of an open [flow] value, a line at the start inside a
    flow value other than its closing bracket, a name or model value that goes on in the next line, or a first line
    that is indented: YAML shapes Claude Code reads that this reader does not."""
    if _odd(text):
        return True
    lines = [line.rstrip("\r") for line in text.split("\n")]
    depth = 0
    for i, line in enumerate(lines):
        inside = depth > 0
        # A quote can throw the bracket count off, so a key-like line inside a flow value may be a key YAML reads.
        if inside and line[:1] not in ("", " ", "\t") and line.rstrip() not in ("]", "}"):
            return True
        if inside or _KEYLINE.match(line) and line.split(":", 1)[1].lstrip()[:1] in ("[", "{"):
            bare = _QUOTED.sub("", _uncomment(line))
            depth = max(0, depth + sum(map(bare.count, "[{")) - sum(map(bare.count, "]}")))
        if inside or not line.strip() or line[0] in " \t#" or line.startswith("- ") or line == "-":
            continue
        if not _KEYLINE.match(line):
            return True
        following = lines[i + 1] if i + 1 < len(lines) else ""
        if (line.split(":", 1)[0] in ("name", "model") and _uncomment(line.split(":", 1)[1])
                and following[:1] in (" ", "\t") and following.strip() and not following.lstrip().startswith("#")):
            return True
    first = next((line for line in lines if line.strip() and not line.lstrip().startswith("#")), "")
    return first[:1] in (" ", "\t") or depth > 0  # a flow value left open is a YAML error Claude Code may read around


_DOUBLE_STOP = _Lazy(r'["\\]')
_ESCAPE = -2


def _quote_end(text: str, start: int) -> int:
    """Just past the quote that closes the quoted scalar opening at `start`, -1 when none does, or _ESCAPE at a
    `\\` escape in double quotes other than `\\"` and `\\\\`, the two measured. `''` is a quote in single ones."""
    i = start + 1
    if text[start] == "'":
        while True:
            i = text.find("'", i)
            if i < 0:
                return -1
            if text[i + 1:i + 2] != "'":
                return i + 1
            i += 2
    while True:
        stop = _DOUBLE_STOP.search(text, i)
        if stop is None:
            return -1
        i = stop.start()
        if text[i] == '"':
            return i + 1
        if text[i + 1:i + 2] not in ('"', "\\"):
            return _ESCAPE
        i += 2


_ITEM = _Lazy(r"-(?:[ \t]|$)")
# How YAML's first read takes an entry of the frontmatter: as it is, an error the retry below mends, or one it doesn't.
_OK, _FAIL, _BROKEN = "ok", "fail", "broken"
# When YAML can't read a frontmatter, Claude Code tries once more with each top-level `key: value` line quoted whose
# value holds one of these, unless it is quoted already or a `[` list that closes on its line. It leaves indented lines.
_SPECIAL = _Lazy(r"[{}\[\]*&#!|>%@`]|: ")
_BLOCK_HEADER = _Lazy(r"[|>](?:[+-]?[1-9]?|[1-9][+-])")
_PROPERTY = _Lazy(r"(&[^\s\[\]{},]+|!!str|!!seq)[ \t]+")
_MAP_KEY = _Lazy(r"""(?:[^\s:#'"\[\]{}&*!|>%@`?,-][^:#]*?|"[^"\\\n]*"|'[^'\n]*'):(?:[ \t]|$)""")
_CONTROL = _Lazy(r"[\x00-\x08\x0b-\x1f\x7f]")
_HASH = _Lazy(r"[ \t]#")  # where a comment may start: a # after a blank
_CLOSER = _Lazy(r"[\]}][ \t]*(?:#.*)?")  # a line at column 0 that closes a flow value
_COMMENT = _Lazy(r"[ \t]+#")
_ESCAPED = _Lazy(r"\\.")
_HEADER = _Lazy(r"[|>]\S*")
_ALIAS = _Lazy(r"\*([^\s\[\]{},]+)")
_ANCHOR = _Lazy(r"[ \t]+&([^\s\[\]{},]+)[ \t]")
_RETRY_KEY = _Lazy(r"[A-Za-z_-]+")
_DIGIT = _Lazy(r"[1-9]")


def _comment(text: str) -> bool:
    """Whether `text` is blank or a comment: what YAML lets follow a value on its line."""
    return not text.strip(" \t") or bool(_COMMENT.match(text))


def _flow(text: str) -> tuple[int, str]:
    """Reads the flow list or map that opens `text` as YAML does: where it stops, and "closed" just past its closing
    bracket, "open" when `text` ends inside it, "error" for a closer of the other kind or more after a quoted item, or
    "odd" for a shape not measured."""
    closers, fresh, empty, paired, i, n = [], True, True, False, 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\n":
            i += 1
        elif c == "#" and i and text[i - 1] in " \t\n":
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif c in "[{":
            if not fresh or closers and closers[-1] == "}" and not paired:
                return i, "odd"
            closers.append("]" if c == "[" else "}")
            fresh, empty, paired, i = True, True, False, i + 1
        elif c in "]}":
            if c != closers[-1]:
                return i, "error"
            if paired and empty:
                return i, "odd"
            closers.pop()
            fresh, empty, paired, i = False, False, False, i + 1
            if not closers:
                return i, "closed"
        elif c == ",":
            if empty:
                return i, "odd"
            fresh, empty, paired, i = True, True, False, i + 1
        elif c == ":" and (i + 1 == n or text[i + 1] in " \t\n,[]{}"):
            if closers[-1] != "}" or paired or empty:
                return i, "odd"
            fresh, empty, paired, i = True, True, True, i + 1
        elif fresh and c in "'\"":
            end = _quote_end(text, i)
            if end < 0:
                return i, "odd"
            j = end
            while j < n and text[j] in " \t\n":
                j += 1
            if j < n and text[j] not in ",]}:" and not (text[j] == "#" and j > end):
                return j, "error"
            fresh, empty, i = False, False, end
        elif fresh and (c in "&*!|>%@`?#" or c == "-" and (i + 1 == n or text[i + 1] in " \t\n")):
            return i, "odd"
        else:
            fresh, empty, i = False, False, i + 1
    return n, "open"


def _value(text: str, anchors: tuple[set[str], str]) -> tuple[str | None, str, bool | None]:
    """How YAML's first read takes a value written after its key's colon: _OK, "error", or None for a shape not measured;
    its kind (empty, plain, quoted, flow, block scalar, or open and openq for a flow or a quote left open on the line);
    and whether it is text, None where that depends on the lines below or is unsure. `anchors`: the names set by a
    top-level `key: &name` line above, and the whole frontmatter."""
    s = text.strip(" \t")
    if not s or s[0] == "#":
        return _OK, "empty", False
    if _CONTROL.search(s):
        return None, "plain", None
    c = s[0]
    if c in "'\"":
        end = _quote_end(s, 0)
        if end == _ESCAPE:
            return None, "quoted", None
        if end < 0:
            return _OK, "openq", None
        if not _comment(s[end:]):
            return "error", "quoted", None
        inner = s[1:end - 1]
        bare = _ESCAPED.sub("", inner) if c == '"' else inner
        return _OK, "quoted", True if bare.strip() else False if not inner else None
    if c in "[{":
        end, how = _flow(s)
        if how == "closed":
            return (_OK, "flow", False) if _comment(s[end:]) else ("error", "flow", None)
        return {"open": (_OK, "open", None), "error": ("error", "flow", None)}.get(how, (None, "flow", None))
    if c in "|>":
        header = _HEADER.match(s)
        if _BLOCK_HEADER.fullmatch(header.group()) and _comment(s[header.end():]):
            return _OK, "block scalar", None
        return (None if _HASH.search(s) else "error"), "plain", None
    if c in "&!":
        found = _PROPERTY.match(s)
        if not found or s[found.end()] in "&!":  # an anchor and a tag together were not measured
            return None, "plain", None
        first, kind, text = _value(s[found.end():], anchors)
        if first == _OK and (kind == "flow" or kind == "plain" and text and found.group(1) != "!!seq"):
            return first, kind, text
        return None, "plain", None
    if c == "*":
        alias = _ALIAS.match(s)
        if not alias or not _comment(s[alias.end():]):
            return None, "plain", None
        if alias.group(1) in anchors[0]:
            return _OK, "plain", None
        return (None if "&" + alias.group(1) in anchors[1] else "error"), "plain", None
    if c in "@`%]}" or c in "-?" and (len(s) == 1 or s[1] in " \t"):
        return "error", "plain", None
    if c == ":" and (len(s) == 1 or s[1] in " \t"):
        return None, "plain", None
    cut = _HASH.search(s)
    plain = s[:cut.start()].rstrip(" \t") if cut else s
    if ":\t" in plain:
        return None, "plain", None
    if ": " in plain or plain.endswith(":"):
        return "error", "plain", None
    return _OK, "plain", False if _NO_STRING.fullmatch(plain) else None if _SIGNED.fullmatch(plain) else True


def _retry_quotes(key: str, text: str) -> bool | None:
    """Whether Claude Code's retry quotes the top-level line `key:` + `text`, None where that wasn't measured. It looks
    at the value up to a ` #`: one in quotes there, or a flow list that closes there, it keeps."""
    value = text.lstrip(" \t")
    if not value.strip() or not _SPECIAL.search(value):
        return False
    if "\\" in value or "\t" in text[:len(text) - len(value)] or not _RETRY_KEY.fullmatch(key):
        return None
    cut = _HASH.search(value)
    bare = value[:cut.start()].rstrip(" \t") if cut else value
    if value[0] in "'\"":
        end = _quote_end(value, 0)
        if end < 0 or end > len(bare) or bare != bare.rstrip(" \t"):
            return None if bare.rstrip(" \t")[-1] == value[0] or end > len(bare) else True
        return False if end == len(bare) else None if bare[-1] == value[0] else True
    if value[0] == "[":
        end, how = _flow(bare)
        if how == "odd":
            return None
        if how == "closed" and not bare[end:].strip(" \t"):
            return False
    return True


def _plain_below(lines: list[str], commented: bool, tab: bool = False) -> str | None:
    """Whether YAML reads `lines` as more of the plain value above them: _OK, _BROKEN, or None where unsure. A comment
    ends the value, so more text after one is an error, as is a line that holds a key. With `tab`, the first line may
    start with a tab, as measured under a value on its key's line; any other tab-led line is unsure."""
    col0 = False
    for line in lines:
        s = line.strip(" \t")
        if not s:
            continue
        if s[0] == "#":
            commented, col0 = True, col0 or line[0] == "#"
            continue
        if line[0] not in (" \t" if tab else " ") or col0:
            return None
        tab = False
        if commented:
            return _BROKEN
        cut = _HASH.search(s)
        plain = s[:cut.start()] if cut else s
        if ": " in plain or plain.rstrip(" \t").endswith(":"):
            return _BROKEN
        if ":\t" in plain or s[0] in "[]{}*&!|>'\"%@`?:,~" or _CONTROL.search(s):
            return None
        commented = bool(cut)
    return _OK


def _content(lines: list[str]) -> list[str]:
    return [line for line in lines if line.strip() and not line.lstrip(" \t").startswith("#")]


def _flow_below(first: str, lines: list[str]) -> tuple[str | None, int]:
    """Whether a flow value left open on `first` closes on the `lines` under it as YAML reads them: _OK, _BROKEN, None,
    or "open" when it never does; and how many of the lines it took."""
    taken = 0
    while taken < len(lines) and (lines[taken][:1] in ("", " ", "\t", "#") or _CLOSER.fullmatch(lines[taken])):
        taken += 1
    if any(line[:1] == "\t" and line.strip(" \t") for line in lines[:taken]):
        return None, taken
    joined = "\n".join([first, *lines[:taken]])
    end, how = _flow(joined)
    if how != "closed":
        return ("open" if how == "open" else _BROKEN if how == "error" else None), taken
    used = joined.count("\n", 0, end)
    if not _comment(joined[end:].split("\n", 1)[0]):
        return _BROKEN, used
    return (_OK if not _content(lines[used:]) else None), used


def _quote_below(first: str, lines: list[str]) -> tuple[str | None, bool | None]:
    """A quoted value left open on `first`: whether YAML reads it closed on the `lines` under it, and if it is text."""
    joined = "\n".join([first, *lines])
    end = _quote_end(joined, 0)
    used = joined.count("\n", 0, end)
    if end == _ESCAPE or end > 0 and any(line[:1] == "\t" and line.strip(" \t") for line in lines[:used]):
        return None, None
    if (end < 0 or any(line[:1] not in ("", " ", "\t") for line in lines[:used])
            or not _comment(joined[end:].split("\n", 1)[0]) or _content(lines[used:])):
        return _BROKEN, None
    inner = joined[1:end - 1]
    return _OK, True if (_ESCAPED.sub("", inner) if first[0] == '"' else inner).strip() else None


def _block_below(lines: list[str], header: str, column: int) -> tuple[str | None, bool]:
    """Whether the text of a block scalar whose key sits at `column` reads as YAML does, and whether it holds any. Text
    less indented than its first line, or a blank line before it that is wider, is an error."""
    digit = _DIGIT.search(header)
    base, widest, held, ended = (column + int(digit.group()) if digit else None), 0, False, False
    for line in lines:
        indent = len(line) - len(line.lstrip(" "))
        if not line.strip(" \t"):
            if base is None and "\t" in line:
                return None, False
            widest = widest if base is not None else max(widest, len(line))
            continue
        if line[indent] == "\t" and (base is None or indent < base):
            return None, held
        if indent <= column:  # a comment at the key's column ends the block
            if line[indent] != "#":
                return None, held
            ended = True
            continue
        if base is None:
            if widest > indent:
                return _BROKEN, True
            base = indent
        if indent < base:
            if line[indent] != "#":
                return _BROKEN, held
            ended = True
            continue
        if ended:
            return None, held
        held = True
    return _OK, held


def _nested(lines: list[str], anchors: tuple[set[str], str]) -> str | None:
    """Whether YAML reads the map or list under a key: _OK, _BROKEN for an error in it, which the retry doesn't mend, or
    None for a shape not measured. A line between two levels is an error, and so is one deeper than a value that isn't
    plain text it can go on."""
    stack, opened, block, last, noted = [], True, None, None, False  # stack: the column and kind of each open level
    for line in lines:
        column = len(line) - len(line.lstrip(" "))
        if block is not None and (column > block or not line.strip()):
            continue
        block = None
        if not line.strip():
            continue
        if line[column] in "#\t":
            if line[column] == "\t":
                return None
            noted = True
            continue
        popped = False
        while stack and stack[-1][0] > column:
            stack.pop()
            popped = True
        if not opened and (not stack or stack[-1][0] < column):
            if popped or noted or last in ("quoted", "flow"):
                return _BROKEN
            if last != "plain":
                return None
            found = _plain_below([line], False)
            if found != _OK:
                return found
            noted = bool(_HASH.search(line))
            continue
        while True:
            item = _ITEM.match(line, column)
            kind = "list" if item else "map"
            if not stack or stack[-1][0] < column:
                stack.append((column, kind))
            elif stack[-1][1] != kind:
                if kind == "list" and opened:
                    stack.append((column, kind))
                elif len(stack) > 1 and stack[-2] == (column, "map"):
                    stack.pop()
                else:
                    return None
            opened = True
            if not item:
                break
            column = item.end()
            while column < len(line) and line[column] in " \t":
                column += 1
            if column == len(line) or line[column] == "#":
                break
            if not (_ITEM.match(line, column) or _MAP_KEY.match(line, column) or line.startswith(("? ", ": "), column)):
                break
        if column == len(line) or line[column] == "#":
            last, noted = "empty", False
            continue
        key = _MAP_KEY.match(line, column)
        value = line[key.end():] if key else line[column + 2:] if line.startswith(("? ", ": "), column) else line[column:]
        first, kind, _ = _value(value, anchors)
        if first == "error":
            return _BROKEN
        if first is None or kind in ("open", "openq") or kind in ("block scalar", "empty") and not key:
            return None
        opened, last = bool(key) and kind == "empty", kind
        noted = kind == "plain" and bool(_HASH.search(value))
        block = column if kind == "block scalar" else None
    return _OK


def _under(lines: list[str], anchors: tuple[set[str], str]) -> tuple[str | None, bool | None]:
    """How YAML reads the value written on the lines under an empty key: _OK, _BROKEN or None, and whether it is text.
    These lines are inside the key's value, so an error in them is one the retry doesn't mend."""
    content = _content(lines)
    if not content:
        return _OK, False
    at = lines.index(content[0])
    line = content[0]
    s = line.strip(" \t")
    if line[0] not in " \t" or _ITEM.match(s) or _MAP_KEY.match(s) or s.startswith("? "):
        listed = line[0] not in " \t" and not _ITEM.match(line)
        return (None if listed else _nested(lines, anchors)), (None if listed else False)
    first, kind, text = _value(s, anchors)
    rest = lines[at + 1:]
    if first == "error":
        return _BROKEN, None
    if first is None:
        return None, None
    if kind == "plain":
        more = _plain_below(rest, bool(_HASH.search(s)))
        return more, (True if _content(rest) else text)
    if kind in ("quoted", "flow"):
        return (_BROKEN if _content(rest) else _OK), text
    if kind == "open":
        found, _ = _flow_below(s, rest)
        return (_BROKEN if found == "open" else found), False
    if kind == "openq":
        return _quote_below(s, rest)
    return _block_below(rest, s, 0)


class _Entry:
    """One top-level key of a frontmatter as YAML reads it, before and after Claude Code's retry."""

    def __init__(self, key: str, text: str, lines: list[str], anchors: tuple[set[str], str],
                 head: tuple[str | None, str, bool | None]) -> None:
        first, kind, self.text = head
        self.quoted = _retry_quotes(key, text)
        content = _content(lines)
        self.below, self.empty = bool(content), kind == "empty"
        if first == "error":
            first = {True: _FAIL, False: _BROKEN}.get(self.quoted)
        elif first == _OK and kind == "empty" and content:
            first, self.text = _under(lines, anchors)
        elif first == _OK and kind == "plain" and content:
            first, self.text = _plain_below(lines, bool(_HASH.search(text)), True), True
        elif first == _OK and kind in ("quoted", "flow") and content:
            first = _BROKEN
        elif first == _OK and kind == "open":
            found, _ = _flow_below(text.strip(" \t"), lines)
            if found == "open":  # never closed: an error, which quoting the line mends when no line under it goes on
                first, self.text = {True: _FAIL, False: _BROKEN}.get(self.quoted), None
            else:
                first, self.text = found, False if found == _OK else None
        elif first == _OK and kind == "openq":
            first, self.text = _quote_below(text.strip(" \t"), lines)
        elif first == _OK and kind == "block scalar":
            first, held = _block_below(lines, text.strip(" \t"), 0)
            self.text = held
        # After the retry: a quoted line is text, and lines under it are an error. A flow value on its line alone reads
        # whether the retry quotes it or not.
        if first == _BROKEN or self.quoted and content:
            self.retry = _BROKEN
        elif first is None or self.quoted is None and not (first == _OK and kind == "flow" and not content):
            self.retry = None
        else:
            self.retry = _OK
        self.first, self.alike = first, True
        self.after = True if self.quoted else self.text if self.quoted is False else None


def _shape(text: str) -> tuple[str | None, dict[str, _Entry] | None]:
    """How Claude Code reads the frontmatter: "calm" (YAML reads it at once), "retry" (only after the retry quotes
    values), "broken" (it reads none of it), or None when unsure; and its top-level keys, None where a line isn't one."""
    if _odd(text):
        return None, None
    lines = text.split("\n")
    crlf = "\r" in text  # every CR here ends a line
    if crlf:
        lines = [line[:-1] if line.endswith("\r") else line for line in lines]
    entries, seen, anchors, i = {}, [], (set(), text), 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip(" \t")[0] == "#":
            i += 1
            continue
        if line[0] == "-" and _ITEM.match(line) and entries:  # a list where the key above has a value: an error the retry leaves
            return "broken", entries
        if not _KEYLINE.match(line):
            return None, None
        key, rest = line.split(":", 1)
        head = _value(rest, anchors)
        j = i + 1
        # A flow value may close at column 0, over one line or more.
        while j < len(lines) and (lines[j][:1] in ("", " ", "\t", "#") or head[1] == "empty" and _ITEM.match(lines[j])
                                  or head[1] == "open" and _CLOSER.fullmatch(lines[j])):
            j += 1
        entry = _Entry(key, rest, lines[i + 1:j], anchors, head)
        if entry.first == _BROKEN:  # no line below can mend it
            return "broken", entries
        seen.append(entry)
        if key in entries:  # Claude Code takes the last of a repeated key, seen only with text in both
            entry.alike = entries[key].alike and (entries[key].text, entries[key].after) == (entry.text, entry.after)
        entries[key] = entry
        anchor = "&" in rest and _ANCHOR.match(rest)
        if anchor:
            anchors[0].add(anchor.group(1))
        i = j
    firsts = [entry.first for entry in seen]
    # A tab-led line was measured only beside values the retry leaves, where the first read and the retry agree.
    tabbed = "\t" in text and any(entry.quoted is not False for entry in seen) and any(
        line[:1] == "\t" and line.lstrip(" \t")[:1] not in ("", "#") for line in lines)
    if _FAIL in firsts:
        retries = [entry.retry for entry in seen]
        if _BROKEN in retries:
            return "broken", entries
        return (None if crlf or tabbed or None in retries else "retry"), entries
    return (None if tabbed or None in firsts else "calm"), entries


def _is_text(state: str | None, entries: dict[str, _Entry] | None, key: str) -> bool | None:
    """Whether Claude Code reads the frontmatter's `key` as text, None where this reader can't tell."""
    entry = (entries or {}).get(key)
    if state == "broken" or entries is not None and entry is None:
        return False
    if entry is None or not entry.alike:
        return None
    if state == "calm":
        return entry.text
    if state == "retry":
        return entry.after
    return False if entry.text is False and entry.after is False else None


def rewritten(state: str | None, entries: dict[str, _Entry] | None, keys: Iterable[str] = ()) -> set[str]:
    """The top-level keys whose value Claude Code's retry may take whole, comment and all, where the retry may run; all
    of `keys` where this reader can't tell the frontmatter's keys."""
    if state not in ("retry", None):
        return set()
    if entries is None:
        return set(keys)
    return {key for key, entry in entries.items() if entry.quoted is not False}


# A top-level line whose key YAML could read as the one asked for: quoted, a complex key, after an anchor or tag, a space
# before the colon. YAML keys are case-sensitive, and Claude Code reads `model` alone, so `Model` is another key.
_MAYBE_KEY = r"""^(?:[?{\[,-][ \t]*|[&!]\S*[ \t]+)*["']?%s["']?[ \t]*(?::|\r*$)"""
# A one-line plain scalar YAML reads as text: no indicator, digit, sign or dot first, no `: ` or ` #` inside, no tab.
_PLAIN = _Lazy(r"(?![-?:,\[\]{}#&*!|>'\"%@`.+\d\s])(?:(?!: | #)[^\t])*(?<![:\s])")
_NO_MODEL = _Lazy(r"|null|Null|NULL|~|''|\"\"")  # YAML values that set no value


def _scalar(text: str, key: str) -> tuple[str | None, bool]:
    """The frontmatter's `key`, and whether this reader is sure of it: sure only of no line whose key could be `key`, or
    of one `key:` line at the top level whose value is one plain or quoted word on that line. Any other shape may set a
    value this reader can't see."""
    lines = text.split("\n")
    first = next((line for line in lines if line.strip() and not line.lstrip().startswith("#")), "")
    maybe = _keyed(_MAYBE_KEY, key)
    keys = [i for i, line in enumerate(lines) if key in line and maybe.match(line)] if key in text else []
    if not keys:
        return None, first[:1] not in (" ", "\t")
    at = keys[0]
    if len(keys) > 1 or not lines[at].startswith(f"{key}:") or first[:1] in (" ", "\t"):
        return None, False
    below = next((line for line in lines[at + 1:] if line.strip() and not line.lstrip().startswith("#")), "")
    if below[:1] in (" ", "\t", "-"):  # the value goes on under the key, which YAML reads as the value
        return None, False
    value = _uncomment(lines[at][len(key) + 1:])
    if _NO_MODEL.fullmatch(value):
        return None, True
    if value[:1] in ("'", '"'):
        inner = value[1:-1]
        quoted = len(value) > 1 and value[-1] == value[0] and value[0] not in inner and "\\" not in inner
        return (inner, True) if quoted and inner and inner == inner.strip() else (None, False)
    return (value, True) if _PLAIN.fullmatch(value) and not _NOT_TEXT.fullmatch(value) else (None, False)


_TOP_KEY = _Lazy(r"\n([A-Za-z_][\w-]*):")  # searched in the text after a line break, which is faster than ^


def read(path: Path, source: str) -> tuple[dict | None, bool]:
    """The file's definition as far as this reader sees it, None when it names no agent Claude Code would load; and
    whether the file is unread: Claude Code may load it, but this reader can't tell what it names or which model it sets."""
    raw = store.read_head(path, HEAD_BYTES)  # however large the file, and never a FIFO in its place
    if raw is None:
        return None, False
    head = raw.decode("utf-8-sig", "replace")
    text = frontmatter(head) if _OPEN.match(head) else ""
    if text is None and len(raw) >= HEAD_BYTES:  # a long file may close past the head
        return None, True
    if not text and source != "plugin":  # no frontmatter, so no name: Claude Code skips the file
        return None, False
    state, entries = ("broken", {}) if text is None else _shape(text)
    # Claude Code skips a project or user file whose frontmatter it can't read, and loads a plugin's under its filename.
    if state == "broken":
        if source != "plugin":
            return None, False
        text, state, entries = "", "calm", {}
    name = _field(text, "name")
    counts = Counter(_TOP_KEY.findall("\n" + text))
    named, described = _is_text(state, entries, "name"), _is_text(state, entries, "description")
    spots, retried = [(entries or {}).get(key) for key in ("name", "model")], rewritten(state, entries)
    # This reader takes the first of a repeated key and Claude Code the last. A name the retry rewrites, or a name or
    # model that goes on in the lines under it, this reader can't see.
    unread = (state is None or named is None or bool(named and name is None) or counts["name"] > 1
              or counts["model"] > 1 or "name" in retried
              or any(spot is not None and spot.below and not spot.empty for spot in spots))
    # Claude Code skips such a project or user file; a plugin agent with no name, or one over 256 UTF-16 units, keeps its
    # filename.
    if name and len(name.encode("utf-16-le")) > 512:
        if source != "plugin":
            return None, unread
        name = None
    if source != "plugin":
        if named is False or described is False:
            return None, False
        if not name or name.startswith("-") or ":" in name:
            return None, unread
        unread = unread or described is None
    model, sure = (None, False) if "model" in retried else _scalar(text, "model")
    hidden = unread or not sure
    return {
        "source": source,
        "name": name or path.stem,
        "model": None if (model or "inherit").lower() == "inherit" else model,
        # An explicit inherit is the agent's own choice of the parent's model, which a missing field isn't.
        "inherits": (model or "").lower() == "inherit",
        "effort": _field(text, "effort"),
        "tools": None if counts["tools"] > 1 else _list(text, "tools"),
        "disallowed": None if counts["disallowedTools"] > 1 else _list(text, "disallowedTools"),
        "memory": "memory" in counts,
        **({"model_unread": True} if hidden else {}),
    }, unread


def parse(path: Path, source: str) -> dict | None:
    return read(path, source)[0]


class _Index:
    """The first definition of each name in `paths`, read in order only as far as a lookup needs."""

    def __init__(self, paths: Iterable[Path], source: str) -> None:
        self.paths, self.source, self.names, self.files = iter(paths), source, {}, {}

    def get(self, name: str) -> dict | None:
        while name not in self.names:
            path = next(self.paths, None)
            if path is None:
                return None
            found = parse(path, self.source)
            if found:
                self.names.setdefault(found["name"], found)
                self.files.setdefault(found["name"], path)
        return dict(self.names[name])


def _indexed(key: tuple, paths: Callable[[], Iterable[Path]], source: str, name: str,
             where: list[Path] | None = None) -> dict | None:
    """The first definition of `name` in `paths`, whose files a hook run reads once however many names it looks up;
    `where` gets its file."""
    index = _run.indexes.get(key) if _run else None
    if index is None:
        index = _Index(paths(), source)
        if _run:
            _run.indexes[key] = index
    found = index.get(name)
    if found and where is not None:
        where.append(index.files[name])
    return found


def _search(folders: list[tuple[str, Path]], name: str, where: list[Path] | None = None) -> dict | None:
    for source, folder in folders:
        found = _indexed(("folder", source, folder), lambda: islice(_markdown_files(folder), 500), source, name, where)
        if found:
            return found
    return None


_SKIP_DIRS = ("node_modules", ".git", "__pycache__")
# A walk's bounds. A repository's .claude/agents can be a symlink to /, which the walk follows (sub-agents.md says
# nothing of symlinks); os.walk recurses before Python 3.12, so depth also keeps it inside the recursion limit.
WALK_ENTRIES = 20000
WALK_DEPTH = 10


def _shallow_walk(root: Path, cut: list[str] | None = None, until: float | None = None):
    """os.walk from `root`, top down, at most WALK_DEPTH folders deep and WALK_ENTRIES entries in all, and only until the
    `until` clock time when given; `cut` collects where it stopped short."""
    seen, top = 0, len(Path(root).parts)
    for current, dirs, files in os.walk(root):
        seen += len(dirs) + len(files)
        late = until is not None and time.monotonic() > until
        if seen > WALK_ENTRIES or late:
            if cut is not None:
                cut.append("time" if late else "entries")
            return
        if len(Path(current).parts) - top >= WALK_DEPTH:
            if dirs and cut is not None:
                cut.append("depth")
            dirs[:] = []
        yield current, dirs, files


def _markdown_files(root: Path, cut: list[str] | None = None, until: float | None = None, walked: list[Path] | None = None):
    """The .md files under `root` in a stable order, skipping dependency and VCS trees; with `cut`, a skipped tree, a
    linked folder or a walk stopped short is noted there, and with `walked`, each folder the walk entered."""
    for current, dirs, files in _shallow_walk(root, cut, until):
        if walked is not None:
            walked.append(Path(current))
        kept = sorted(d for d in dirs if d not in _SKIP_DIRS)
        if cut is not None and len(kept) < len(dirs):
            cut.append("skipped")
        if cut is not None and any(os.path.islink(os.path.join(current, d)) for d in kept):
            cut.append("symlink")  # the walk doesn't follow a linked folder, which Claude Code may
        dirs[:] = kept
        for name in sorted(files):
            if name.lower().endswith(".md"):
                yield Path(current) / name


def _plugin(plugin: str, ours: bool) -> tuple[list[Path], list[Path]]:
    """The plugin's install folders and the agent files its manifests list, read once in a hook run."""
    if _run and plugin in _run.plugins:
        return _run.plugins[plugin]
    roots = [cfg.PLUGIN_ROOT] if ours else installed_roots(plugin)
    found = roots, [path for root in roots for path in _listed(plugin, root)] if not ours else []
    if _run:
        _run.plugins[plugin] = found
    return found


def _uninstalled(root: Path, leaf: str, where: list[Path] | None = None) -> dict | None:
    """A plugin agent of a plugin with no install record: the files its manifest names, else its agents folder, else
    any agents folder in it."""
    named = [root / item for item in named_paths(manifest(root).get("agents")) if _inside(root / item, root)]
    if named:
        return _indexed(("listed at", root), lambda: named, "plugin", leaf, where)
    return _search([("plugin", root / "agents")], leaf, where) \
        or _indexed(("walk", root), lambda: _agent_files(root), "plugin", leaf, where)


def _agent_files(root: Path) -> list[Path]:
    try:
        return [p for p in islice(_markdown_files(root), 2000) if "agents" in p.parts]
    except OSError:
        return []


def plugins_folder() -> Path:
    """Where Claude Code keeps its plugin install records and cache: `CLAUDE_CODE_PLUGIN_CACHE_DIR`, which it reads only
    from the launch environment and the user's settings, as a hook gets it, a relative one from the folder it started
    in, else `plugins` in its config folder."""
    moved = os.environ.get("CLAUDE_CODE_PLUGIN_CACHE_DIR", "")
    if not moved.strip() or "\0" in moved:
        return store.claude_home() / "plugins"
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd(), os.path.expanduser(moved))


def installed_roots(plugin: str | None = None) -> list[Path]:
    """The folders an installed plugin, or every one, may run from (`run_folders`), by Claude Code's install record, with no
    folder walk, so a plugin it doesn't list (one loaded for the session, or from a skills folder) isn't found."""
    def read() -> list[Path]:
        roots: list[Path] = []
        record = _load(plugins_folder() / "installed_plugins.json").get("plugins")
        for key, installs in record.items() if isinstance(record, dict) else []:
            if plugin is not None and str(key).split("@")[0] != plugin:
                continue
            for install in installs if isinstance(installs, list) else [installs]:
                roots += run_folders(str(key), install)
        return list(dict.fromkeys(roots))
    return list(cfg._kept(("installed roots", plugins_folder(), plugin), read))


LOCAL_SOURCES = ("directory", "file")  # the marketplace sources whose folder Claude Code uses in place


def local_markets() -> dict[str, Path]:
    """The root of each marketplace added from a local folder or file, by the marketplace's name."""
    def read() -> dict[str, Path]:
        found: dict[str, Path] = {}
        for market, known in _load(plugins_folder() / "known_marketplaces.json").items():
            source, root = (known.get("source"), known.get("installLocation")) if isinstance(known, dict) else (None, None)
            if isinstance(source, dict) and source.get("source") in LOCAL_SOURCES and isinstance(root, str) \
                    and "\0" not in root and os.path.isabs(root):
                found[market] = Path(os.path.normpath(root))
        return found
    return cfg._kept(("local markets", plugins_folder()), read)


def run_folders(key: str, install: object) -> list[Path]:
    """The folders the plugin `key`, a `name@marketplace` id, may run from, given its install record or {}. Claude Code
    loads a relative source of a local marketplace from the marketplace's folder and never from `installPath`, and any
    other source from `installPath` (measured on 2.1.352, 2.1.354 and 2.1.355). Both where the marketplace doesn't say, or
    changed since the start."""
    install = install if isinstance(install, dict) else {}
    path = install.get("installPath")
    cached = [Path(path)] if isinstance(path, str) and "\0" not in path else []
    name, _, market = key.partition("@")
    top = local_markets().get(market)
    if top is None:
        return cached
    declared = install.get("entryDeclarations")
    declared = declared.get("relativeSource") if isinstance(declared, dict) else None

    def read() -> list[Path]:
        entry = next(iter(_entries(market).get(name, ())), {})
        now, sure = _source_folder(top, entry.get("source")), not market_moved(market)
        if sure and isinstance(entry.get("source"), dict):
            return cached
        if sure and now is not None and os.path.isdir(now):
            return [now]
        then = _source_folder(top, declared)
        return list(dict.fromkeys([*(folder for folder in (now, then) if folder is not None), *cached]))
    return list(cfg._kept(("run folders", top, key, str(path), str(declared)), read))


def _source_folder(top: Path, source: object) -> Path | None:
    """The folder a relative `source` names in the marketplace at `top`, a bare name under its `metadata.pluginRoot`, or
    None where Claude Code takes it for no such folder."""
    if not isinstance(source, str) or "\0" in source or os.name != "nt" and "\\" in source:
        return None
    if source != "." and not source.startswith(("./", ".\\")):
        metadata = _load(top / ".claude-plugin" / "marketplace.json").get("metadata")
        base = metadata.get("pluginRoot") if isinstance(metadata, dict) else None
        if not source or not isinstance(base, str) or "\0" in base or "/" in source or "\\" in source:
            return None
        source = os.path.join(base, source)
    if os.path.isabs(source) or os.path.splitdrive(source)[0] or ".." in Path(source).parts:
        return None
    try:
        os.fsencode(source)
    except UnicodeEncodeError:
        return None
    return Path(os.path.normpath(top / source))


def market_moved(market: str) -> bool:
    """Whether what a local marketplace says may have changed since Claude Code started: its file, or where it is. One
    that is local no more counts where the start record holds it, since an update of a git one looks just like a move."""
    top, began = local_markets().get(market), launch.started(os.environ.get("CLAUDE_PID"))
    held = _record(began).get(LOCAL)
    held = held if isinstance(held, dict) else {}
    if top is None:
        return market in held and _written_since(market, began)
    return began is None or cfg._kept(("market moved", top, began), lambda: _since(
        top / ".claude-plugin" / "marketplace.json", began)) or held.get(market) != str(top) and _written_since(market, began)


def _written_since(market: str, began: float | None) -> bool:
    """Whether Claude Code wrote its record of a marketplace at or after `began`, or it can't be read."""
    at = _written(market)
    return at is None or began is None or at >= began


def _written(market: str) -> float | None:
    """When Claude Code last wrote its record of a marketplace, None where that can't be read."""
    def read() -> float | None:
        from datetime import datetime  # here, not at the top: only a local marketplace needs it
        known = _load(plugins_folder() / "known_marketplaces.json").get(market)
        try:
            return datetime.fromisoformat(known["lastUpdated"].replace("Z", "+00:00")).timestamp()
        except (AttributeError, KeyError, OverflowError, TypeError, ValueError):
            return None
    return cfg._kept(("market written", market), read)


def _load(path: Path) -> dict:
    return cfg._kept(("json", path), lambda: store.load_dict(path))


def manifest(root: Path) -> dict:
    """The plugin.json of the plugin installed at `root`."""
    return _load(root / ".claude-plugin" / "plugin.json")


def manifests(root: Path, plugin: str | None = None) -> list[dict]:
    """The plugin.json of the plugin installed at `root`, and its entry in each marketplace it was installed from, whose
    component fields Claude Code adds to it."""
    return [manifest(root)] + [entry for name, market in _installs().get(str(root), ()) if plugin in (None, name)
                               for entry in _entries(market).get(name, ())]


def plugin_ids(root: Path) -> list[str]:
    """The `name@marketplace` ids the plugin at `root` is installed as, or is listed as in a local marketplace."""
    return [f"{name}@{market}" for name, market in _installs().get(str(root), [])]


def _installs() -> dict[str, list[tuple[str, str]]]:
    """The plugin and marketplace names each folder a plugin may run from goes under."""
    def read() -> dict:
        found: dict[str, list[tuple[str, str]]] = {}
        record = _load(plugins_folder() / "installed_plugins.json").get("plugins")
        for key, installs in record.items() if isinstance(record, dict) else []:
            name, _, market = str(key).partition("@")
            for install in installs if isinstance(installs, list) else [installs]:
                for root in run_folders(str(key), install):
                    if (name, market) not in found.setdefault(str(root), []):
                        found[str(root)].append((name, market))
        for market in local_markets():
            for name in _entries(market):
                for root in run_folders(f"{name}@{market}", {}):
                    if (name, market) not in found.setdefault(str(root), []):
                        found[str(root)].append((name, market))
        return found
    return cfg._kept(("installs", plugins_folder()), read)


def _entries(market: str) -> dict[str, list[dict]]:
    """A marketplace's entries by plugin name."""
    def read() -> dict:
        found: dict[str, list[dict]] = {}
        location = _load(plugins_folder() / "known_marketplaces.json").get(market)
        location = location.get("installLocation") if isinstance(location, dict) else None
        listed = _load(Path(location) / ".claude-plugin" / "marketplace.json").get("plugins") if isinstance(location, str) else None
        for entry in listed if isinstance(listed, list) else []:
            if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                found.setdefault(entry["name"], []).append(entry)
        return found
    return cfg._kept(("entries", plugins_folder(), market), read)


def listed_plugins(market: str) -> list[str]:
    """The names a marketplace lists its plugins by."""
    return list(_entries(market))


def named_paths(value: object) -> list[str]:
    """The paths a manifest field names, given as one or as a list."""
    return [item for item in ([value] if isinstance(value, str) else value if isinstance(value, list) else [])
            if isinstance(item, str) and item]


def _listed(plugin: str, root: Path) -> list[Path]:
    """The agent files the plugin's manifest and marketplace entry name, which replace the agents/ scan when any are
    named."""
    # Claude Code doesn't load a listed path that escapes the plugin root.
    return [root / item for source in manifests(root, plugin) for item in named_paths(source.get("agents"))
            if _inside(root / item, root)]


def _inside(path: Path, root: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError):  # a symlink loop, or a NUL in a marketplace file's path
        return False


def _folder(folder: Path, budget: _Budget) -> tuple[list[tuple[Path, dict]], bool]:
    """The agents a project agents folder defines, and whether it holds anything Claude Code may load that this reader
    can't see: an unread file, files past the walk's bounds, or more than the read budget. Read once per budget."""
    key = str(folder)
    if key not in budget.folders:
        budget.start()  # the walk counts against the time too, so a folder of no .md files can't outlast it
        cut: list[str] = [] if time.monotonic() <= budget.until else ["time"]
        walked: list[Path] = []
        paths = [] if cut else list(islice(_markdown_files(folder, cut, budget.until, walked), PROJECT_FILES + 1))
        found: list[tuple[Path, dict]] = []
        unread = bool(cut) or len(paths) > PROJECT_FILES
        for path in [] if unread else paths:
            definition, unread = read(path, "project") if budget.take(path) else (None, True)
            if unread:
                break
            if definition:
                found.append((path, definition))
        budget.folders[key] = ([], True, paths + walked) if unread else (found, False, paths + walked)
    return budget.folders[key][:2]


def _scan(folder: Path, name: str, budget: _Budget, after: float | None = None) -> tuple[list[dict], bool]:
    """The readable agents called `name` in a project agents folder, and whether the folder holds anything unread: with
    `after`, an agent file or a folder in it changed since then counts, since Claude Code may still run what it read
    before, a file since removed included, and so does a folder that is not the one the session started with."""
    found, unread = _folder(folder, budget)
    if after is not None and not unread:
        seen = _remembered(after)
        since = read_at(folder, after)
        unread = (seen is not None and str(folder) in seen and not same_folder(folder, seen[str(folder)])) \
            or (folder.is_dir() and any(_changed(path, since) for path in budget.folders[str(folder)][2]))
    return [dict(d) for path, d in found if d["name"] == name], unread


FOLDERS = "agent-folders"  # what each project agents folder was when a Claude Code process's first session started
LOCAL = "local markets"  # in a process's record, the marketplaces local as it started and their folders, null where not known


# Before 3.12 Windows gives a 64-bit file number, which ReFS may give two folders; a final path doesn't repeat.
NUMBERS_REPEAT = os.name == "nt" and sys.version_info < (3, 12)


def _identity(path: Path | str) -> tuple | str | None:
    """The folder a path leads to, however many links lead there: by device and file number, with its final path where
    numbers may repeat; None where it can't be read. Where the file system gives no number it is the path itself, which
    tells no swap. A removal, or else a swap or a link pointed elsewhere, changes it."""
    try:
        info = os.stat(path)
    except (OSError, ValueError):
        return None
    if not info.st_ino:
        return str(path)
    if NUMBERS_REPEAT:
        try:
            return info.st_dev, info.st_ino, os.path.realpath(path)
        except (OSError, ValueError):
            return info.st_dev, info.st_ino, str(path)
    return info.st_dev, info.st_ino


def same_folder(path: Path | str, was: object) -> bool:
    """Whether `path` leads to the folder a record kept as `was`, which JSON keeps as a list."""
    return _identity(path) == (tuple(was) if isinstance(was, list) else was)


def remember_folders(projects: Iterable[Path], roots: Iterable[Path] = (), source: str | None = "startup",
                     listed: Iterable[Path] = (), skills: Callable[[list[str]], dict] | None = None) -> None:
    """Keeps what each project's agents folder is, the folders skills were looked for in (`roots`), the ones a local
    settings file lists (`listed`) and what `skills(made)` gives, once per Claude Code process, which reads its agents and
    skills when it starts: a later session start in it, after a clear or a compaction, keeps the first. Only a session
    start as the process starts names worktrees it made: `source` startup, or a resume or fork its arguments asked for."""
    pid = os.environ.get("CLAUDE_PID")
    began = launch.started(pid)
    if began is None:
        return
    seen = {str(path): _identity(path) for path in dict.fromkeys(p / ".claude" / "agents" for p in projects)}
    kept = [str(root) for root in dict.fromkeys(roots)]
    found, _ = launch.options(launch.argv(pid))
    asked = any(option == "--worktree" for option, _ in found)
    resumed = any(option in ("--resume", "--continue", "--fork-session") for option, _ in found)
    starting = source == "startup" or (source in ("resume", "fork") and resumed)
    linked, made = [], []
    for root in dict.fromkeys(roots):
        main = cfg.main_checkout(root)
        if not main:
            continue
        # A worktree this process made, as --worktree does, was read after it was made, not at the start.
        here = starting and asked and _since(root / ".git", began)
        made += [str(root)] if here else []
        linked.append([str(main), str(root), *(_there_at(root, kind, began, here) for kind in ("skills", "commands"))])

    def keep(data: dict) -> None:
        last = max((v for v in reversed(list(data.values())) if isinstance(v, dict)), default={},
                   key=lambda v: v["_at"] if store.is_number(v.get("_at")) else 0)
        # A record lasts while its process runs, so no number of later sessions pushes it out.
        for key in [k for k, v in data.items() if k != str(pid) and not (isinstance(v, dict) and _same_start(v, launch.started(k)))]:
            del data[key]
        if not (isinstance(data.get(str(pid)), dict) and _same_start(data[str(pid)], began)):
            held = _held_by(skills, made)
            data[str(pid)] = {"started": began, "folders": seen, "roots": kept, "through": linked, "made": made,
                              "listed": [str(folder) for folder in listed], "skills": held is not None and
                              _keep_skills(pid, began, held), "_at": store.now()}
            # One this process moved before this hook ran was still local when the last one started.
            before = last[LOCAL] if isinstance(last.get(LOCAL), dict) else dict.fromkeys(
                _load(plugins_folder() / "known_marketplaces.json"))
            local = local_markets()
            # Claude Code dates each record it writes, so one with no date moved only where it left the folder it was last in.
            new = {m for m in {*before, *local} if _written_since(m, began) and (
                _written(m) or before.get(m) not in (None, str(local.get(m))))}
            data[str(pid)][LOCAL] = {**{m: str(top) for m, top in local.items()}, **dict.fromkeys(new)}
        _sweep_skills(data)
    try:
        store.try_update(store.data_dir() / f"{FOLDERS}.json", keep, durable=False, patient=True)
    except OSError:
        pass
    for key in (("agent folders", pid), ("recorded skills", pid), ("made around", pid)):
        (cfg.memo or {}).pop(key, None)


def _skills_path(pid: object) -> Path | None:
    """The file of what a process's first session start kept for the skill lookup, apart from the shared record, so a
    hook reads only its own process's."""
    return store.data_dir() / f"{FOLDERS}-{pid}.json" if isinstance(pid, str) and pid.isdigit() else None


def _keep_skills(pid: object, began: float, held: dict) -> bool:
    path = _skills_path(pid)
    try:
        store.write_atomic(path, json.dumps({"started": began, "skills": held}, separators=(",", ":"))) if path else None
    except (OSError, TypeError, ValueError):
        return False
    return path is not None


def _sweep_skills(data: dict) -> None:
    """Removes the skill files of processes the shared record no longer holds, but not one a session start may be
    writing a record for now."""
    try:
        for path in store.data_dir().glob(f"{FOLDERS}-*.json"):
            if path.stem[len(FOLDERS) + 1:] not in data and path.stat().st_mtime < time.time() - 60:
                path.unlink(missing_ok=True)
    except OSError:
        pass


def _held_by(skills: Callable[[list[str]], dict] | None, made: list[str]) -> dict | None:
    try:
        return skills(made) if skills else None
    except (OSError, ValueError):
        return None


def recorded_skills() -> dict:
    """What this process's first session start kept for the skill lookup (`skills.start_folders`), or {}."""
    pid = os.environ.get("CLAUDE_PID")

    def read() -> object:
        began, path = launch.started(pid), _skills_path(pid)
        if path is None or _record(began).get("skills") is not True:
            return None
        try:
            data = store.loads(path.read_bytes())
        except (OSError, ValueError):
            return None
        return data.get("skills") if isinstance(data, dict) and _same_start(data, began) else None
    kept = cfg._kept(("recorded skills", pid), read)
    return kept if isinstance(kept, dict) else {}


def _record(began: float | None) -> dict:
    """What the Claude Code process started at `began` kept when its first session started, or {}."""
    pid = os.environ.get("CLAUDE_PID")
    entry = cfg._kept(("agent folders", pid), lambda: store.load_entry(FOLDERS, pid)) if began is not None else {}
    return entry if began is not None and _same_start(entry, began) else {}


def _remembered(began: float) -> dict | None:
    """The agents folders the Claude Code process started at `began` had when its first session started, or None."""
    folders = _record(began).get("folders")
    return folders if isinstance(folders, dict) else None


def made_around() -> frozenset[str]:
    """`around` for the worktrees this process made, as its first session start recorded them."""
    pid = os.environ.get("CLAUDE_PID")
    return cfg._kept(("made around", pid), lambda: around(_record(launch.started(pid)).get("made")))


def made_trees() -> tuple[Path, ...]:
    """The worktrees this process made, as its first session start recorded them."""
    made = _record(launch.started(os.environ.get("CLAUDE_PID"))).get("made")
    return tuple(Path(tree) for tree in made if isinstance(tree, str)) if isinstance(made, list) else ()


def around(trees: object) -> frozenset[str]:
    """The folder that holds each worktree in `trees` and the `.claude` folder above it, which Claude Code changes as it
    makes the worktree."""
    found: set[str] = set()
    for tree in (Path(t) for t in trees if isinstance(t, (str, Path))) if isinstance(trees, (list, tuple)) else ():
        claude = next((folder for folder in tree.parents if folder.name.lower() == ".claude"), None)
        found |= {str(tree.parent), str(claude)} if claude is not None else set()
    return frozenset(found)


def recorded(project: Path, roots: bool = False) -> list[Path]:
    """The project folders this session's first start looked at, for agents or with `roots` for skills: Claude Code
    loaded from them even where a walk now stops sooner, as after a `git init` below them. With no record but a known
    start, every folder from `project` and the session's start folder up to the home folder."""
    began = launch.started(os.environ.get("CLAUDE_PID"))
    entry = _record(began)
    if not entry:
        return [] if began is None else _up_to_home([project, cfg.project_dir()])
    if roots:
        kept = entry.get("roots")
        return [Path(r) for r in kept if isinstance(r, str)] if isinstance(kept, list) else []
    folders = entry.get("folders")
    return [Path(key).parent.parent for key in folders] if isinstance(folders, dict) else []


def recorded_listed() -> list[Path]:
    """The folders a local settings file listed when this session first started."""
    kept = _record(launch.started(os.environ.get("CLAUDE_PID"))).get("listed")
    return [Path(folder) for folder in kept if isinstance(folder, str) and "\0" not in folder] if isinstance(kept, list) else []


def _there_at(tree: Path, kind: str, began: float, made: bool) -> bool:
    """Whether the worktree `tree` had a `.claude/<kind>` folder when the process that started at `began` read it: at
    that start, or as it is now where the process made the worktree itself."""
    folder = tree / ".claude" / kind
    return os.path.isdir(folder) and (made or not any(_since(path, began) for path in (tree / ".claude", folder)))


def _since(path: Path, began: float) -> bool:
    """Whether `path` itself, not what a link leads to, was made, moved or changed at or after `began`, or can't be read,
    by `launch.changed_by`. Off Windows nothing sets the status change time back, so a link or a reset time can't hide a
    change. Nor can a move, except on HFS+, where only the folder's own time shows it."""
    try:
        info = os.lstat(path)
    except (OSError, ValueError):
        return True
    return launch.changed_by(info) >= began


def read_at(folder: Path, began: float) -> float:
    """When the Claude Code process that started at `began` read `folder`: at that start, or for a folder in a worktree
    the process made itself, by its first session start, when the record was kept."""
    entry = _record(began)
    at, made = entry.get("_at"), entry.get("made")
    if not isinstance(at, (int, float)) or not isinstance(made, list) or not made:
        return began
    where = Path(os.path.realpath(folder))
    trees = [Path(os.path.realpath(tree)) for tree in made if isinstance(tree, str)]
    return max(at, began) if any(where == tree or tree in where.parents for tree in trees) else began


def recorded_through() -> list[tuple[Path, Path, bool, bool]]:
    """Each linked worktree this session's first start looked in: its main checkout, the worktree, and whether the
    worktree had a skills folder and a commands folder of its own then."""
    pairs = _record(launch.started(os.environ.get("CLAUDE_PID"))).get("through")
    if not isinstance(pairs, list):
        return []
    return [(Path(main), Path(own), skills, commands) for main, own, skills, commands
            in (p for p in pairs if isinstance(p, list) and len(p) == 4)
            if isinstance(main, str) and isinstance(own, str) and isinstance(skills, bool) and isinstance(commands, bool)]


def _same_start(entry: dict, began: float | None) -> bool:
    # Linux's start time reads a few hundredths late, and a reused pid starts at another time.
    started = entry.get("started")
    return isinstance(started, (int, float)) and isinstance(began, (int, float)) and abs(started - began) < 1


def _up_to_home(starts: Iterable[Path]) -> list[Path]:
    """Each start and every folder above it, up to the home folder, which is left out."""
    try:
        home = Path.home().resolve()
    except (OSError, RuntimeError, KeyError):
        home = None
    found: list[Path] = []
    for start in starts:
        for folder in (start, *start.parents):
            try:
                if folder.resolve() == home:
                    break
            except (OSError, RuntimeError):
                pass
            found.append(folder)
    return list(dict.fromkeys(found))


def _stand_in(name: str) -> dict:
    return {"source": "project", "name": name, "model": None, "inherits": False, "effort": None, "tools": None,
            "disallowed": None, "unread": True}


# Claude Code's own helpers, which edit no file; claude-code-guide has Bash too but runs at lookup, as Explore and Plan do.
READ_ONLY_HELPERS = ("web-fetch", "claude-code-guide")


def unseen(name: str) -> dict:
    """The stand-in for an agent Claude Code may know that this reader finds no file for; one of its own helpers gets a
    reader's tools, so it runs at lookup."""
    return {**_stand_in(name), **({"tools": ["Read", "WebFetch"]} if name in READ_ONLY_HELPERS else {})}


def blind(definition: dict | None) -> bool:
    """Whether the agent's file may set a model this reader can't see: a stand-in, or a file whose `model` value it
    couldn't read."""
    return bool(definition and (definition.get("unread") or definition.get("model_unread")))


def _project(name: str, projects: list[Path], budget: _Budget, after: float | None = None,
             either: list[dict] | None = None) -> dict | None:
    """The project's agent `name`, nearest folder first. A folder Claude Code may read differently, two files of the one
    name, or the same name with another model in a second folder give a stand-in with no model of its own, which the
    router holds to the cap as it does any agent that names none. Where every folder was read, `either` gets each file's
    definition with that stand-in, since any of them may run."""
    found, twins = [], False
    for folder in projects:
        matches, unread = _scan(folder / ".claude" / "agents", name, budget, after)
        if unread:
            return _stand_in(name)
        twins = twins or len(matches) > 1
        found += matches
    if twins or len({(d["model"], d["inherits"], blind(d)) for d in found}) > 1:
        if either is not None:
            either += found
        return _stand_in(name)
    return found[0] if found else None


AGENTS_JSON_MAX = 1 << 20  # what this reader takes of a `--agents` file


def above_project(name: str, managed: Path | None, argv: list[str] | None, cwd: Path, limited: bool = True) -> dict | None:
    """The agent `name` from where Claude Code ranks agents over a project's: the managed settings folder's
    `.claude/agents`, then the session's last `--agents` JSON, or the file holding it that `-p` takes. A stand-in when that
    JSON can't be read with confidence, or when the arguments can't be read for sure, as for a `--bg` session, whose
    process gets them another way; None when neither names it. Not `limited`, what can't be read is None too, so the
    project's agents are looked up for the session bound."""
    found = _search([("user", managed / ".claude" / "agents")], name) if managed is not None else None
    if found:
        return found
    parsed, sure = launch.options(argv)
    given = launch.last(parsed, "--agents")
    blind = {**_stand_in(name), "source": "user"}
    if not sure:
        # Where no argument can be read for sure, nothing is known.
        return {**blind, "unsure_arguments": True} if argv and limited else None
    found = None if given is None else _given(name, given, None if launch.moved(parsed) else cwd, blind)
    return found if limited or found is not blind else None


def _given(name: str, value: str, cwd: Path | None, blind: dict) -> dict | None:
    """The agent `name` in one `--agents` value, inline JSON or a file's path, a relative one read from `cwd`, the
    folder the session started in (None where that isn't known)."""
    if not value.lstrip().startswith("{"):
        path = Path(os.path.expanduser(value))
        if not path.is_absolute():
            if cwd is None:
                return blind
            path = Path(os.environ.get("CLAUDE_PROJECT_DIR") or cwd) / path
        raw = store.read_head(path, AGENTS_JSON_MAX + 1)
        if raw is None or len(raw) > AGENTS_JSON_MAX or _changed(path, launch.started(os.environ.get("CLAUDE_PID"))):
            return blind
        value = raw.decode("utf-8-sig", "replace")
    try:
        data = store.loads(value, parse_int=store.short_int)
    except ValueError:
        return blind
    if not isinstance(data, dict):
        return blind
    entry = data.get(name)
    if entry is None:
        return None
    model = entry.get("model") if isinstance(entry, dict) else 0
    if model is not None and not isinstance(model, str):
        return blind
    texts = lambda key: [t for t in entry[key] if isinstance(t, str)] or None if isinstance(entry.get(key), list) else None
    effort = entry.get("effort")
    return {"source": "user", "name": name, "model": None if (model or "inherit").lower() == "inherit" else model,
            "inherits": (model or "").lower() == "inherit", "effort": effort if isinstance(effort, str) else None,
            "tools": texts("tools"), "disallowed": texts("disallowedTools"), "memory": entry.get("memory") is not None}


def _changed(path: Path, after: float | None) -> bool:
    """Whether the file changed after `after`, the Claude Code process's start, so it may not hold what Claude Code read
    then; never where the start isn't known."""
    if after is None:
        return False
    try:
        stat = path.stat()
    except OSError:
        return True
    # A rewrite can set the change time back, or a move bring an older file in; off Windows neither sets the status time back.
    return launch.changed_by(stat) >= after


def at_start(name: str, project: Path, added: Iterable[Path], began: float) -> dict | None:
    """The project agent `name` in the folders the session that started at `began` recorded then; None where it recorded none
    or they hold none, and a stand-in where a file or folder changed since, a link gives the agent, or another folder may."""
    then = [Path(folder).parent.parent for folder in _remembered(began) or ()]
    budget = _run or _Budget()
    if not _project(name, then, budget, began):
        return None
    folders = list(dict.fromkeys([*then, *cfg.agent_folders(project), *added]))
    # A link on the way to a file can be pointed elsewhere, which neither the file nor its folder shows.
    linked = any(agent["name"] == name and path.is_symlink() for folder in folders
                 for path, agent in _folder(folder / ".claude" / "agents", budget)[0])
    return _stand_in(name) if linked else _project(name, folders, budget, began)


def _in_listed(name: str, folders: list[Path], budget: _Budget, after: float | None,
               either: list[dict] | None = None) -> dict | None:
    """The agent `name` of the folders a local settings file lists, which Claude Code ranks below the project's agents and
    above the user's. With `after`, only a change to a file of that name counts, since other work may change such a folder."""
    found = _project(name, folders, budget, either=either)
    changed = found and after is not None and any(
        agent["name"] == name and _changed(path, after) for folder in folders
        for path, agent in _folder(folder / ".claude" / "agents", budget)[0])
    if changed and either is not None:
        either.clear()
    return _stand_in(name) if changed else found


def find_each(agent_type: str, project: Path, first: Iterable[Path] = (), start: Path | None = None,
              **lookup) -> list[tuple[dict, Path | None, Path | None]]:
    """Each definition the agent's name may run, with its file and plugin folder where it is a plugin's. A colon name gives
    one from each `first` plugin folder and the installed one, since either may run; else `find` gives one, or each of the
    files between which it can't tell. With `start`, the session's start folder, the user's own agent of the name comes
    with a project file from any other folder: Claude Code ranks that file below the user's until its folder is trusted."""
    if ":" not in agent_type:
        either: list[dict] = []
        found = find(agent_type, project, either=either, **lookup)
        each = either or ([found] if found else [])
        if start and found and found["source"] == "project":
            own = _search([("user", store.claude_home() / "agents")], agent_type)
            if own and not _scan(start / ".claude" / "agents", agent_type, _run or _Budget())[0]:
                each = [*each, own]
        return [(definition, None, None) for definition in each]
    plugin, name = agent_type.split(":", 1)
    leaf, each = name.split(":")[-1], []
    for root in first:
        where: list[Path] = []
        found = _uninstalled(root, leaf, where)
        each += [(found, where[0] if where else None, root)] if found else []
    where = []
    found = find(agent_type, project, where=where, **lookup)
    if found:
        roots = _plugin(plugin, plugin == cfg.PLUGIN_NAME)[0]
        file = where[0] if where else None
        each.append((found, file, next((root for root in roots if file and root in file.parents), None)))
    return each


def find(agent_type: str, project: Path, every: bool = False, added: Iterable[Path] = (),
         after: float | None = None, listed: Iterable[Path] = (), first: Iterable[Path] = (),
         where: list[Path] | None = None, either: list[dict] | None = None) -> dict | None:
    """The agent's definition, or None when it can't be found, so an agent we can't see keeps any model of its own. With
    `every`, project agents come from every folder Claude Code loads them from, whoever owns it, and `added` folders'
    own `.claude/agents`, for a check that only refuses; `listed` folders' come after those. With `after`, a project file
    of the agent's name changed since then gives the stand-in. A plugin agent is looked for in the `first` plugin folders
    before the installed ones: a session's plugin replaces an installed one of its name. `where` gets a plugin agent's
    file, and `either` the definitions a stand-in for more than one readable file may run."""
    if ":" in agent_type:
        plugin, name = agent_type.split(":", 1)
        leaf = name.split(":")[-1]
        for root in first:
            found = _uninstalled(root, leaf, where)
            if found:
                return found
        ours = plugin == cfg.PLUGIN_NAME
        roots, named = _plugin(plugin, ours)
        if named:
            return _indexed(("listed", plugin), lambda: named, "plugin", leaf, where)
        found = _search([("plugin", root / "agents") for root in roots], leaf, where)
        if found or ours:
            return found
        # A plugin may keep its agents somewhere other than agents/.
        for root in roots:
            found = _indexed(("walk", root), lambda: _agent_files(root), "plugin", leaf, where)
            if found:
                return found
        return None
    if every:
        folders = list(dict.fromkeys([*cfg.agent_folders(project), *added, *(recorded(project) if after is not None else ())]))
    else:
        folders = cfg.project_folders(project)
    budget = _run or _Budget()
    found = _project(agent_type, folders, budget, after, either) or _in_listed(agent_type, list(listed), budget, after, either) \
        or _search([("user", store.claude_home() / "agents")], agent_type)
    if found:
        return found
    if agent_type in BUILTIN:
        return {"source": "builtin", "name": agent_type, "model": None, "effort": None}
    return None


for _key, _lazy in list(globals().items()):
    if type(_lazy) is _Lazy:
        _lazy.name = _key
del _key, _lazy
