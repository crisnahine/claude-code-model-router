"""Find an agent's definition, wherever it comes from: the project, the user's own
agents, this plugin, another installed plugin, or Claude Code's built-ins."""
from __future__ import annotations

import os
import re
import time
from bisect import bisect_right
from collections.abc import Callable, Iterable
from itertools import accumulate, islice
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


def _field(block: str, name: str) -> str | None:
    """A plain or quoted scalar on the key's own line, or None when it is empty, a quote is left open or it has an escape."""
    found = re.search(r"^%s:(.*)$" % re.escape(name), block, re.M)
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
        value = inner.strip()
    return value or None


# A tool entry as sub-agents.md writes them: Read, Bash(git status), mcp__github__*, Agent(worker, researcher).
_TOOL = re.compile(r"[A-Za-z_*][\w*.-]*(?:\(.*\))?")
_NOT_TEXT = re.compile(r"(?i)null|~|true|false|yes|no|on|off|[-+.\d]+")  # scalars YAML reads as no string
# A name or description Claude Code reads as no text: empty, null, a boolean or a number.
_NO_STRING = re.compile(r"(?i)|''|\"\"|null|~|true|false|[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?")


def _is_text(block: str, key: str) -> bool:
    """Whether the frontmatter's `key` is text to Claude Code, on its own line or on the indented lines under it. A map or
    a list is not, though a flow one with more after it is, as Claude Code quotes the value when YAML can't read it."""
    found = re.search(r"^%s:(.*)$" % key, block, re.M)
    if not found:
        return False
    value = _uncomment(found.group(1))
    if value:
        bare = _QUOTED.sub("", value)
        flow = sum(map(bare.count, "[{")) == sum(map(bare.count, "]}")) and value[0] in "[{" and bare[-1:] in ("]", "}")
        return not (flow or _NO_STRING.fullmatch(value))
    below = re.match(r"\n[ \t]+([^\s#].*)", block[found.end():])
    line = _uncomment(below.group(1)) if below else ""
    return bool(line) and not (_ITEM.match(line) or _KEY_INSIDE.search(_QUOTED.sub('""', line)))


def _uncomment(text: str) -> str:
    """`text` without a YAML comment: a # at the start or after a blank, outside quotes."""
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
    lines = [line.rstrip("\r") for line in block.split("\n")]
    at = next((i for i, line in enumerate(lines) if re.match(r"%s:(?:[ \t]|$)" % re.escape(name), line)), None)
    if at is None:
        return None
    value, following = _uncomment(lines[at][len(name) + 1:]), lines[at + 1:]
    below = _below(following)
    if not value:
        if below and all(re.match(r"-(?:\s|$)", line) for line in below):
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
_OPEN = re.compile(r"---(?:[^\S\n]|\ufeff)*(?:\n|$)")


def frontmatter(head: str) -> str | None:
    """What lies between the opener and the first `---` after it, mid-line too, where Claude Code closes the frontmatter
    of an agent or a skill file; None with no opener or no close."""
    opener = _OPEN.match(head)
    close = head.find("---", opener.end()) if opener else -1
    return head[opener.end():close] if close >= 0 else None


# Line breaks a YAML reader may split on that this reader doesn't: a CR alone, NEL, and the Unicode line and paragraph
# separators.
_ODD_BREAK = re.compile(r"\r(?!\n|\Z)|[\x85\u2028\u2029]")
_KEYLINE = re.compile(r"[A-Za-z_][\w-]*:(?:[ \t]|$)")
_QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'")


def _odd_shape(text: str) -> bool:
    """Whether the frontmatter has a line break this reader doesn't split on, a top-level line that is not `key: value`,
    a `- item`, a comment or part of an open [flow] value, a line at the start inside a flow value other than its
    closing bracket, a name or model value that goes on in the next line, or a first line that is indented: YAML shapes
    Claude Code reads that this reader does not."""
    if _ODD_BREAK.search(text):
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


_ITEM = re.compile(r"-(?:[ \t]|$)")
_KEY_INSIDE = re.compile(r":(?:[ \t]|$)")


def _broken(text: str) -> bool:
    """Whether YAML reads none of the frontmatter, in the shapes Claude Code 2.1.351 was measured to fail on. Other YAML
    errors aren't caught, so a False here proves nothing."""
    if _ODD_BREAK.search(text):  # YAML splits lines this reader doesn't
        return False
    lines = [line.rstrip("\r") for line in text.split("\n")]
    joined, starts = "\n".join(lines), list(accumulate((len(line) + 1 for line in lines), initial=0))
    after, i = None, 0  # what the last key's value was: quoted, plain, flow, literal (| or >), or None if unsure
    while i < len(lines):
        line, i = lines[i], i + 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t":
            # A quoted or flow value can't go on below its line; a plain one can, but with no key inside.
            keyed = _KEY_INSIDE.search(re.split(r"[ \t]#", line, maxsplit=1)[0])
            if after in ("quoted", "flow") or after == "plain" and keyed:
                return True
            continue
        if _ITEM.match(line):  # a list where the key above already has a value
            if after:
                return True
            continue
        value, after = _uncomment(line.split(":", 1)[1]) if _KEYLINE.match(line) else "", None
        if value[:1] in ("'", '"'):
            end = _quote_end(joined, starts[i - 1] + line.index(value[0], line.index(":")))
            if end < 0:
                return True
            last = bisect_right(starts, end - 1) - 1  # the line the quote closes on
            tail = joined[end:starts[last] + len(lines[last])].lstrip(" \t")
            if any(row[:1] not in ("", " ", "\t") for row in lines[i:last + 1]):
                return True
            if tail and not tail.startswith(("#", ": ")):  # YAML reads `"a": b` as a map, but not `"a":b` or `"a":`
                return True
            i, after = last + 1, None if tail.startswith(":") else "quoted"
        elif _ITEM.match(value):
            return True
        elif value[:1] in ("|", ">"):
            after = "literal"
        elif value[:1] in ("[", "{"):
            bare = _QUOTED.sub("", value)
            closed = sum(map(bare.count, "[{")) == sum(map(bare.count, "]}")) and bare[-1:] in ("]", "}")
            after = "flow" if closed else None
        elif value and value[0] not in "&!*?%@`,:" and not _KEY_INSIDE.search(value):
            after = "plain"
    return False


def _quote_end(text: str, start: int) -> int:
    """Just past the quote that closes the quoted scalar opening at `start`, or -1: `\\` escapes in double quotes, and
    `''` is a quote in single ones."""
    quote, i = text[start], start + 1
    while i < len(text):
        if text[i] == "\\" and quote == '"' or text[i:i + 2] == "''" and quote == "'":
            i += 2
        elif text[i] == quote:
            return i + 1
        else:
            i += 1
    return -1


# A top-level line whose key YAML could read as the one asked for: quoted, a complex key, after an anchor or tag, a space
# before the colon. YAML keys are case-sensitive, and Claude Code reads `model` alone, so `Model` is another key.
_MAYBE_KEY = r"""(?:[?{\[,-][ \t]*|[&!]\S*[ \t]+)*["']?%s["']?[ \t]*(?::|$)"""
# A one-line plain scalar YAML reads as text: no indicator, digit, sign or dot first, no `: ` or ` #` inside, no tab.
_PLAIN = re.compile(r"(?![-?:,\[\]{}#&*!|>'\"%@`.+\d\s])(?:(?!: | #)[^\t])*(?<![:\s])")
_NO_MODEL = re.compile(r"|null|Null|NULL|~|''|\"\"")  # YAML values that set no value


def _scalar(text: str, key: str) -> tuple[str | None, bool]:
    """The frontmatter's `key`, and whether this reader is sure of it: sure only of no line whose key could be `key`, or
    of one `key:` line at the top level whose value is one plain or quoted word on that line. Any other shape may set a
    value this reader can't see."""
    lines = [line.rstrip("\r") for line in text.split("\n")]
    first = next((line for line in lines if line.strip() and not line.lstrip().startswith("#")), "")
    maybe = re.compile(_MAYBE_KEY % re.escape(key))
    keys = [i for i, line in enumerate(lines) if maybe.match(line)]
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


def _keys(text: str, key: str) -> int:
    return len(re.findall(r"^%s:" % key, text, re.M))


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
    # Claude Code skips a project or user file whose frontmatter it can't read, and loads a plugin's under its filename.
    if text is None or _broken(text):
        if source != "plugin":
            return None, False
        text = ""
    name = _field(text, "name")
    # Claude Code takes the last of a repeated key, this reader the first.
    unread = (_keys(text, "name") > 1 or _keys(text, "model") > 1 or (name is None and _is_text(text, "name"))
              or _odd_shape(text))
    # Claude Code skips such a project or user file; a plugin agent with no name, or one over 256 UTF-16 units, keeps its
    # filename.
    if name and len(name.encode("utf-16-le")) > 512:
        if source != "plugin":
            return None, unread
        name = None
    if source != "plugin" and (not name or name.startswith("-") or ":" in name
                               or not (_is_text(text, "name") and _is_text(text, "description"))):
        return None, unread
    model, sure = _scalar(text, "model")
    hidden = unread or not sure
    return {
        "source": source,
        "name": name or path.stem,
        "model": None if (model or "inherit").lower() == "inherit" else model,
        # An explicit inherit is the agent's own choice of the parent's model, which a missing field isn't.
        "inherits": (model or "").lower() == "inherit",
        "effort": _field(text, "effort"),
        "tools": _list(text, "tools"),
        "disallowed": _list(text, "disallowedTools"),
        "memory": _keys(text, "memory") > 0,
        **({"model_unread": True} if hidden else {}),
    }, unread


def parse(path: Path, source: str) -> dict | None:
    return read(path, source)[0]


class _Index:
    """The first definition of each name in `paths`, read in order only as far as a lookup needs."""

    def __init__(self, paths: Iterable[Path], source: str) -> None:
        self.paths, self.source, self.names = iter(paths), source, {}

    def get(self, name: str) -> dict | None:
        while name not in self.names:
            path = next(self.paths, None)
            if path is None:
                return None
            found = parse(path, self.source)
            if found:
                self.names.setdefault(found["name"], found)
        return dict(self.names[name])


def _indexed(key: tuple, paths: Callable[[], Iterable[Path]], source: str, name: str) -> dict | None:
    """The first definition of `name` in `paths`, whose files a hook run reads once however many names it looks up."""
    index = _run.indexes.get(key) if _run else None
    if index is None:
        index = _Index(paths(), source)
        if _run:
            _run.indexes[key] = index
    return index.get(name)


def _search(folders: list[tuple[str, Path]], name: str) -> dict | None:
    for source, folder in folders:
        found = _indexed(("folder", source, folder), lambda: islice(_markdown_files(folder), 500), source, name)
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


def _agent_files(root: Path) -> list[Path]:
    try:
        return [p for p in islice(_markdown_files(root), 2000) if "agents" in p.parts]
    except OSError:
        return []


def installed_roots(plugin: str | None = None) -> list[Path]:
    """Install folders of a plugin, or of every plugin, from Claude Code's install record alone, one file read and no
    folder walk, so a plugin it doesn't list (`--plugin-dir`) isn't found."""
    roots: list[Path] = []
    record = _load(store.claude_home() / "plugins" / "installed_plugins.json").get("plugins")
    for key, installs in record.items() if isinstance(record, dict) else []:
        if plugin is not None and str(key).split("@")[0] != plugin:
            continue
        for install in installs if isinstance(installs, list) else [installs]:
            if isinstance(install, dict) and isinstance(install.get("installPath"), str) and "\0" not in install["installPath"]:
                roots.append(Path(install["installPath"]))
    return list(dict.fromkeys(roots))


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


def _installs() -> dict[str, list[tuple[str, str]]]:
    """The plugin and marketplace names each install folder is recorded under."""
    def read() -> dict:
        found: dict[str, list[tuple[str, str]]] = {}
        record = _load(store.claude_home() / "plugins" / "installed_plugins.json").get("plugins")
        for key, installs in record.items() if isinstance(record, dict) else []:
            name, _, market = str(key).partition("@")
            for install in installs if isinstance(installs, list) else [installs]:
                path = install.get("installPath") if isinstance(install, dict) else None
                if isinstance(path, str) and (name, market) not in found.setdefault(path, []):
                    found[path].append((name, market))
        return found
    return cfg._kept(("installs", store.claude_home()), read)


def _entries(market: str) -> dict[str, list[dict]]:
    """A marketplace's entries by plugin name."""
    def read() -> dict:
        found: dict[str, list[dict]] = {}
        location = _load(store.claude_home() / "plugins" / "known_marketplaces.json").get(market)
        location = location.get("installLocation") if isinstance(location, dict) else None
        listed = _load(Path(location) / ".claude-plugin" / "marketplace.json").get("plugins") if isinstance(location, str) else None
        for entry in listed if isinstance(listed, list) else []:
            if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                found.setdefault(entry["name"], []).append(entry)
        return found
    return cfg._kept(("entries", store.claude_home(), market), read)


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
        now = _identity(folder)
        since = read_at(folder, after)
        unread = (seen is not None and seen.get(str(folder), now) != now) \
            or (folder.is_dir() and any(_changed(path, since) for path in budget.folders[str(folder)][2]))
    return [dict(d) for path, d in found if d["name"] == name], unread


FOLDERS = "agent-folders"  # what each project agents folder was when a Claude Code process's first session started


def _identity(folder: Path) -> list | None:
    """The device and inode of the folder an agents path leads to, or None: what a swap, a removal or a link pointed
    elsewhere changes."""
    try:
        info = os.stat(folder)
    except OSError:
        return None
    return [info.st_dev, info.st_ino]


def remember_folders(projects: Iterable[Path], roots: Iterable[Path] = (), source: str | None = "startup",
                     listed: Iterable[Path] = ()) -> None:
    """Keeps what each project's agents folder is, the folders skills were looked for in (`roots`) and the ones a local
    settings file lists (`listed`), once per Claude Code process, which reads its agents and skills when it starts: a later session start in it, after a clear or a
    compaction, keeps the first. Only a session start as the process starts names worktrees it made: `source` startup, or
    a resume or fork its arguments asked for."""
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
        # A record lasts while its process runs, so no number of later sessions pushes it out.
        for key in [k for k, v in data.items() if k != str(pid) and not (isinstance(v, dict) and _same_start(v, launch.started(k)))]:
            del data[key]
        if not (isinstance(data.get(str(pid)), dict) and _same_start(data[str(pid)], began)):
            data[str(pid)] = {"started": began, "folders": seen, "roots": kept, "through": linked, "made": made,
                              "listed": [str(folder) for folder in listed],
                              "_at": store.now()}
    try:
        store.try_update(store.data_dir() / f"{FOLDERS}.json", keep, durable=False, patient=True)
    except OSError:
        pass


def _record(began: float | None) -> dict:
    """What the Claude Code process started at `began` kept when its first session started, or {}."""
    entry = store.load_entry(FOLDERS, os.environ.get("CLAUDE_PID")) if began is not None else {}
    return entry if began is not None and _same_start(entry, began) else {}


def _remembered(began: float) -> dict | None:
    """The agents folders the Claude Code process started at `began` had when its first session started, or None."""
    folders = _record(began).get("folders")
    return folders if isinstance(folders, dict) else None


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
    """Whether `path` itself, not what a link leads to, was made, moved or changed at or after `began`, or can't be read.
    Nothing sets the status change time back, so a link, a move or a reset time can't hide a change."""
    try:
        info = os.lstat(path)
    except (OSError, ValueError):
        return True
    return max(info.st_mtime, info.st_ctime) >= began


def read_at(folder: Path, began: float) -> float:
    """When the Claude Code process that started at `began` read `folder`: at that start, or for a folder in a worktree
    the process made itself, by its first session start, when the record was kept."""
    entry = _record(began)
    at, made = entry.get("_at"), entry.get("made")
    if not isinstance(at, (int, float)) or not isinstance(made, list):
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


def _project(name: str, projects: list[Path], budget: _Budget, after: float | None = None) -> dict | None:
    """The project's agent `name`, nearest folder first. A folder Claude Code may read differently, two files of the one
    name, or the same name with another model in a second folder give a stand-in with no model of its own, which the
    router holds to the cap as it does any agent that names none."""
    chosen = None
    for folder in projects:
        matches, unread = _scan(folder / ".claude" / "agents", name, budget, after)
        if unread or len(matches) > 1:
            return _stand_in(name)
        if matches and chosen is None:
            chosen = matches[0]
        elif matches and (matches[0]["model"], matches[0]["inherits"]) != (chosen["model"], chosen["inherits"]):
            return _stand_in(name)
    return chosen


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
        # Where no argument can be read at all, as on Windows, nothing is known.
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
    # A rewrite can set the change time back, or a move bring an older file in; neither sets the status time back.
    return max(stat.st_mtime, stat.st_ctime) > after


def _in_listed(name: str, folders: list[Path], budget: _Budget, after: float | None) -> dict | None:
    """The agent `name` of the folders a local settings file lists, which Claude Code ranks below the project's agents and
    above the user's. With `after`, only a change to a file of that name counts, since other work may change such a folder."""
    found = _project(name, folders, budget)
    changed = found and after is not None and any(
        agent["name"] == name and _changed(path, after) for folder in folders
        for path, agent in _folder(folder / ".claude" / "agents", budget)[0])
    return _stand_in(name) if changed else found


def find(agent_type: str, project: Path, every: bool = False, added: Iterable[Path] = (),
         after: float | None = None, listed: Iterable[Path] = ()) -> dict | None:
    """The agent's definition, or None when it can't be found, so an agent we can't see keeps any model of its own. With
    `every`, project agents come from every folder Claude Code loads them from, whoever owns it, and `added` folders'
    own `.claude/agents`, for a check that only refuses; `listed` folders' come after those. With `after`, a project file
    of the agent's name changed since then gives the stand-in."""
    if ":" in agent_type:
        plugin, name = agent_type.split(":", 1)
        leaf = name.split(":")[-1]
        ours = plugin == cfg.PLUGIN_NAME
        roots, named = _plugin(plugin, ours)
        if named:
            return _indexed(("listed", plugin), lambda: named, "plugin", leaf)
        found = _search([("plugin", root / "agents") for root in roots], leaf)
        if found or ours:
            return found
        # A plugin may keep its agents somewhere other than agents/.
        for root in roots:
            found = _indexed(("walk", root), lambda: _agent_files(root), "plugin", leaf)
            if found:
                return found
        return None
    if every:
        folders = list(dict.fromkeys([*cfg.agent_folders(project), *added, *(recorded(project) if after is not None else ())]))
    else:
        folders = cfg.project_folders(project)
    budget = _run or _Budget()
    found = _project(agent_type, folders, budget, after) or _in_listed(agent_type, list(listed), budget, after) \
        or _search([("user", store.claude_home() / "agents")], agent_type)
    if found:
        return found
    if agent_type in BUILTIN:
        return {"source": "builtin", "name": agent_type, "model": None, "effort": None}
    return None
