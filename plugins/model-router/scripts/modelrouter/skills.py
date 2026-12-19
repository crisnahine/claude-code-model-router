"""A skill with `context: fork` starts a subagent on its own `model`, or its agent's, and no Agent call carries either
(skills.md, Run skills in a subagent), so the hook on the Skill tool holds that model to the user's limits. It can only
refuse the call: a Skill call has no model to rewrite."""
from __future__ import annotations

import copy
import functools
import itertools
import os
import re
import stat
import sys
import time
import zlib
from collections import deque
from collections.abc import Iterable, Iterator
from pathlib import Path

from . import agents, launch, router, session, settings, spawn, store, transcript
from . import config as cfg

SCAN_DIRS = 20000  # folders walked below the repository for nested .claude/skills folders
SCAN_FILES = 1000  # skill files read to match a name
SCAN_ENTRIES = 5000  # folders listed in one folder; files are not counted
SCAN_WORK = 300_000_000  # work one search may do listing folders and reading files and rules, about a second
OPEN_SECONDS = 4.0  # with no limit set, where a cut refuses nothing, well inside the hooks' 8 and 10 s timeouts
LINK_WORK = 100_000  # telling where a link leads, which may run a chain of links
ADD_DIRS = 20  # folders named by --add-dir that are searched; more stop the search short
LISTED_DIRS = 500  # the same for folders a local settings file lists, where only the folder's own .claude is read
PLUGIN_DIRS = 20  # folders a session loads plugins from that are searched; more refuse a plugin's skill under a limit
# Claude Code loads no skills folder's SKILL.md past SKILL_BYTES, and no command file or plugin skill past FILE_BYTES
# (measured on 2.1.351 and 2.1.352).
SKILL_BYTES = 1_000_000
FILE_BYTES = 1 << 20
Found = tuple[Path, str]  # a skill file and where it comes from: "project", "user", "plugin" or "synced"
SYNCED = "anthropic-skills"  # the prefix of a skill Claude Code synced from claude.ai
LOADS = "nested-loads"  # per Claude Code process and session: how far each transcript was read, and what it says
LOADS_KEPT = 2000  # nested folders kept per session; past it every name a nested skill may take is refused
LOAD_MARK = b'"dynamic_skill"'
LOAD_CHUNK = 1 << 23
LINE_MAX = 1 << 26
LISTING = b'"type":"skill_listing"'
MOVED = b'<local-command-stdout>Moved to '
REQUEST = b'{"type":"api-request"'  # Claude Code writes one before each model turn, after the last turn's loads
# Measured on 2.1.351 and 2.1.352: Read, Edit and Write load a nested folder's skills; Glob, Grep and Bash don't.
FILE_TOOLS = frozenset({"Read", "Edit", "Write", "NotebookEdit", "MultiEdit"})
FILE_CALL = re.compile(rb'"name":"(?:Read|Edit|Write|NotebookEdit|MultiEdit)"')
# The skills Claude Code 2.1.351 and 2.1.352 bundle, which run over a nested skill of the name.
BUNDLED = frozenset({"dataviz", "update-config", "keybindings-help", "code-review", "simplify", "fewer-permission-prompts",
                     "loop", "claude-api", "workflow-authoring", "run", "plugin-authoring", "init", "security-review"})
# Measured on 2.1.351 and 2.1.352: Claude Code offers no nested skill whose `name` has a letter or a colon right after a
# colon, and none whose folder name has a colon.
NO_NESTED = re.compile(r":[A-Za-z:]")
# Windows Python reads no status change time, so a rename in a folder shows only in that folder's own write time.
WRITE_TIMES = os.name == "nt"


class _Search:
    """What one lookup may spend on folders, files and work; `cut` says it ran out, or left folders unlisted. Under a limit
    the counts are the whole limit, so a slow disk or a busy machine doesn't change what is found. `until`, a clock time
    given only where no limit is set, also stops it. With `unsure`, a skill file whose `name` this reader can't tell may
    be the one asked for, and `guessed` holds each such file found. `forms` holds the text and model a plugin's manifest
    gives a command, by the file it names."""

    def __init__(self, unsure: bool = False, until: float | None = None) -> None:
        self.dirs, self.files, self.work, self.cut, self.unsure = SCAN_DIRS, SCAN_FILES, SCAN_WORK, False, unsure
        self.until = until
        self.guessed: set[Path] = set()
        self.forms: dict[Path, list[tuple[bytes | None, str | None]]] = {}
        self.homes: dict[Path, Path] = {}  # the plugin folder of each plugin file found
        self.read: dict[Path, dict] = {}
        self.looked: list[Path] = []  # the skills and commands folders listed
        self.kinds: dict[Path, str] = {}  # each listed folder's kind: "skills", "commands" or "plugin"
        self.wanted: dict[Path, set[str]] = {}  # the names a "commands" folder was searched for, which go by file name
        self.within: dict[Path, Path] = {}  # the plugin folder of each listed folder in a plugin
        self.dropped: list[Path] = []  # files Claude Code loads none of for their size
        self.broad: set[Path] = set()  # folders listed for a skill whose own folder or `name` holds a colon name
        self.answered = False  # a plugin Claude Code surely loaded has the colon name, which no skill in `broad` can take
        self.below = False  # a nested skills folder holds a skill of the bare name
        self.gone: list[Path] = []  # folders Claude Code loaded skills from after its start that changed since
        self.untold = ""  # why the transcript can't tell what Claude Code loaded after its start, see `_rows`

    def listed(self, folder: Path, kind: str, name: str | None = None) -> None:
        """Keeps `folder` as listed, with its kind, and for a commands folder the name it was searched for."""
        self.looked.append(folder)
        if self.kinds.get(folder) != "plugin":
            self.kinds[folder] = kind
        if name is not None:
            self.wanted.setdefault(folder, set()).add(name)

    def _out(self) -> bool:
        out = self.work < 0 or (self.until is not None and time.monotonic() > self.until)
        self.cut = self.cut or out
        return out

    def charge(self, ignore: _Ignore) -> bool:
        """Takes the work `ignore` did; False once the search has done all it may."""
        self.work, ignore.spent = self.work - ignore.spent, 0
        return not self._out()

    def pay(self, units: int) -> bool:
        """Takes `units` of work; False once the search has done all it may."""
        self.work -= units
        return not self._out()

    def spend(self, what: str) -> bool:
        left = getattr(self, what)
        if left <= 0 or self._out():
            self.cut = True
            return False
        setattr(self, what, left - 1)
        return True


class _Ignore:
    """The folders git ignores below a repository root, as far as its .git/info/exclude and root .gitignore say so in a
    name or path pattern of printable ASCII with `*`, `?`, a leading `**/` or trailing `/**`, or a `!` that takes one
    back. Claude Code loads no nested skills folder from a folder git ignores. With no repository it loads them all, so
    nothing is skipped there (measured on 2.1.351 and 2.1.352). A folder stays searched where a `.gitignore` between the
    root and it holds a `!` line or is read short, where a `!` line has a shape this reader doesn't follow, or where its
    path isn't ASCII, since git matches the bytes of the composed name. A `!` line matches without case, so it takes
    back more."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.count = 0  # rules kept, so the last one that matches wins
        self.loose = False
        self.spent = 0  # work done since the search last took it, in units of about one character compared
        self.backs: dict[Path, bool] = {}  # whether a folder's own .gitignore holds a `!` line
        # A rule without `*` or `?`, or a name rule with one `*` at an end, by what it matches: (kind, taken back, text),
        # to the place of the last such rule and whether it takes back. `files` leaves out rules that name folders only.
        self.any: dict[tuple[str, bool, str], tuple[int, bool]] = {}
        self.files: dict[tuple[str, bool, str], tuple[int, bool]] = {}
        self.sizes: dict[tuple[str, bool], set[int]] = {}
        # Any other rule: (place, taken back, regular expression, names folders only, what it tests, its segments), where
        # it tests the folder's name ("name"), the whole path ("path"), the path's last segments ("tail") or segments above
        # the folder ("within").
        self.wild: list[tuple[int, bool, str, bool, str, int]] = []
        self.tests: dict[tuple[str, int, bool], tuple[re.Pattern, int]] = {}
        self.above: dict[tuple[tuple[str, ...], bool], tuple[int, bool]] = {}
        if cfg.has_git(root):
            for path, in_tree in ((root / ".git" / "info" / "exclude", False), (root / ".gitignore", True)):
                lines, short = _lines(path, in_tree)
                self.loose = self.loose or short
                self.spent += sum(len(line) + 512 for line in lines)
                for line in lines:
                    self._add(line)

    def _add(self, line: str) -> None:
        back = line.startswith("!")
        line = line[1:] if back else line
        if not line or (line.startswith("#") and not back):
            return
        folders = line.endswith("/")  # git drops one slash; one more left makes a rule that matches nothing
        line = line[:-1] if folders else line
        anywhere = line.startswith("**/")
        line = line[3:] if anywhere else line
        anchored = not anywhere and "/" in line  # before `/**` goes: git anchors `docs/**` to the root
        deep = line.endswith("/**")  # what is in the folder at any depth, not the folder itself
        line = line[:-3] if deep else line
        segments = (line[1:] if line.startswith("/") and not anywhere else line).split("/")
        text = "/".join(segments).lower() if back else "/".join(segments)
        alone = not anchored and not deep and len(segments) == 1
        kind = "name" if alone else ("path" if not deep else "under") if anchored else "within" if deep else "tail"

        def plain(part: str) -> bool:
            return "*" not in part and "?" not in part and len(part) <= LITERAL

        key = (("name", text) if alone and plain(text) else
               ("end", text[1:]) if alone and text.startswith("*") and plain(text[1:]) else
               ("start", text[:-1]) if alone and text.endswith("*") and plain(text[:-1]) else
               (kind, text) if plain(text.replace("/", "")) and len(segments) <= SEGMENTS else None)
        if (not _PLAIN_RULE.fullmatch(line) or "" in segments or any("**" in seg for seg in segments)
                or (key is None and (len(self.wild) >= WILD_RULES or len(text) > LITERAL))):
            # A rule this reader can't match as git does, or one past what it tests: a plain one is dropped and a `!`
            # one may take back anything, so either way the folder stays searched.
            self.loose = self.loose or back
            return
        self.count += 1
        if key is None:
            body = "/".join(map(_glob, segments)) + ("/.+" if anchored and deep else "")
            self.wild.append((self.count, back, body, folders, "path" if anchored else kind, len(segments)))
            return
        kind, text = key
        self.any[(kind, back, text)] = (self.count, back)
        if not folders:
            self.files[(kind, back, text)] = (self.count, back)
        self.sizes.setdefault((kind, back), set()).add(len(text) if kind in ("end", "start") else len(segments))

    def _filed(self, parts: tuple[str, ...], link: bool):
        """The place of each kept literal rule that matches the folder itself, and whether it takes back."""
        table = self.files if link else self.any
        for back in (False, True):
            names = tuple(part.lower() for part in parts) if back else parts
            name, depth = names[-1], len(names)
            keys = [("name", back, name), ("path", back, "/".join(names))]
            keys += [("end", back, name[len(name) - size:]) for size in self.sizes.get(("end", back), ()) if size <= len(name)]
            keys += [("start", back, name[:size]) for size in self.sizes.get(("start", back), ()) if size <= len(name)]
            keys += [("under", back, "/".join(names[:size])) for size in self.sizes.get(("under", back), ()) if size < depth]
            keys += [("tail", back, "/".join(names[depth - size:])) for size in self.sizes.get(("tail", back), ())
                     if size <= depth]
            self.spent += sum(len(key[2]) + 128 for key in keys)
            yield from (table[key] for key in keys if key in table)

    def _match(self, kind: str, size: int, link: bool, text: str) -> tuple[int, bool]:
        """The last other rule of this kind and size that matches the text."""
        if (kind, size, link) not in self.tests:
            # Last rule first, so the first alternative that matches is the one git applies.
            rules = [(place, back, body) for place, back, body, folders, tests, segments in reversed(self.wild)
                     if tests == kind and (size == segments or kind in ("name", "path")) and not (folders and link)]
            # Each `*` in a rule may scan the text once more.
            self.tests[(kind, size, link)] = (re.compile("|".join(
                f"(?P<r{place}>{'(?i:' + body + ')' if back else body})" for place, back, body in rules) or "(?!)"),
                sum(1 + body.count("*") for *_, body in rules))
        test, weight = self.tests[(kind, size, link)]
        self.spent += (len(text) + 16) * weight
        found = test.fullmatch(text) if weight else None
        place = int(found.lastgroup[1:]) if found else -1
        return (place, next(back for at, back, *_ in self.wild if at == place)) if found else (-1, False)

    def _within(self, names: tuple[str, ...], link: bool) -> tuple[int, bool]:
        """The last rule that ends in `/**` with no anchor and matches segments of `names`, which are above the folder."""
        if not names:
            return (-1, False)
        if (names, link) not in self.above:
            table, best = self.files if link else self.any, self._within(names[:-1], link)
            for back in (False, True):
                folded = tuple(name.lower() for name in names) if back else names
                for size in self.sizes.get(("within", back), ()):
                    if size <= len(names):
                        key = ("within", back, "/".join(folded[len(names) - size:]))
                        self.spent += len(key[2]) + 128
                        best = max(best, table.get(key, (-1, False)))
            for size in {segments for *_, tests, segments in self.wild if tests == "within"}:
                if size <= len(names):
                    best = max(best, self._match("within", size, link, "/".join(names[len(names) - size:])))
            self.above[(names, link)] = best
        return self.above[(names, link)]

    def skips(self, folder: Path, link: bool = False) -> bool:
        """Whether git ignores the folder, its parent searched; `link` says it is a symlink, which git reads as a file."""
        if self.loose or not self.count:
            return False
        try:
            parts = folder.relative_to(self.root).parts
        except ValueError:
            return False
        if not parts or len(parts) > DEPTH or not all(map(str.isascii, parts)):
            return False  # git matches the bytes of the composed name, which this reader can't always tell
        best = max([(-1, False), *self._filed(parts, link), self._within(parts[:-1], link),
                    self._match("name", 0, link, parts[-1]), self._match("path", 0, link, "/".join(parts))]
                   + [self._match("tail", size, link, "/".join(parts[len(parts) - size:]))
                      for size in {segments for *_, tests, segments in self.wild if tests == "tail"} if size <= len(parts)])
        if best[0] < 0 or best[1]:
            return False
        return not any(map(self._takes_back, (self.root.joinpath(*parts[:i]) for i in range(1, len(parts)))))

    def _takes_back(self, folder: Path) -> bool:
        if folder not in self.backs:
            # Any `!` may start a line that takes a folder back, so it keeps the folder searched.
            path = folder / ".gitignore"
            raw = b"" if path.is_symlink() else store.read_head(path, IGNORE_BYTES + 1, follow=False) or b""
            self.spent += 1000 + len(raw) // 2
            self.backs[folder] = len(raw) > IGNORE_BYTES or b"!" in raw
        return self.backs[folder]


def _glob(segment: str) -> str:
    """One path segment's pattern as a regular expression that can't backtrack without end: each run between two `*`
    takes its first place, as fnmatch does."""
    def plain(text: str) -> str:
        return "".join("[^/]" if c == "?" else re.escape(c) for c in text)
    pieces = segment.split("*")
    if len(pieces) == 1:
        return plain(segment)
    middle = "".join(f"(?=(?P<g{n}>[^/]*?{plain(piece)}))(?P=g{n})" for n, piece in zip(_GROUPS, pieces[1:-1]))
    return plain(pieces[0]) + middle + "[^/]*" + plain(pieces[-1])


_GROUPS = itertools.count()


IGNORE_BYTES, IGNORE_LINES = 1 << 20, 100_000
# Past these a plain rule hides nothing and a `!` one keeps every folder searched, so a large ignore file can't slow the
# search: rules other than plain names and paths, characters in a rule or plain piece, segments in a plain path, and depth.
WILD_RULES, LITERAL, SEGMENTS, DEPTH = 32, 64, 8, 32
# Printable ASCII with no bracket or backslash: `*`, `?` and plain characters read here as git's wildmatch reads them, and
# brackets, escapes, control characters and Unicode forms may not.
_PLAIN_RULE = re.compile(r"[ -Z^-~]+")


def _lines(path: Path, in_tree: bool = False) -> tuple[list[str], bool]:
    """A .gitignore's lines as git splits them, and whether it holds more than this reader reads. Git reads no .gitignore
    in the work tree that is a symlink."""
    if in_tree and path.is_symlink():
        return [], False
    raw = store.read_head(path, IGNORE_BYTES + 1, follow=not in_tree) or b""
    text = raw[:IGNORE_BYTES].decode("utf-8-sig", "replace")
    lines = [line[:-1] if line.endswith("\r") else line for line in text.split("\n", IGNORE_LINES)]
    more = len(lines) > IGNORE_LINES and lines[IGNORE_LINES] != ""  # what is left past the last line read
    return [line.split("\0", 1)[0].rstrip(" ") for line in lines[:IGNORE_LINES]], len(raw) > IGNORE_BYTES or more


def guard(hook_input: dict, snap: settings.Snapshot) -> dict | None:
    """The PreToolUse answer for a Skill call: a refusal naming the skill's file where it forks a subagent onto a model
    outside the user's limits (or, with none set, a project's skill above the session's model), else nothing."""
    name = cfg.tool_input(hook_input).get("skill")
    return _check(name.strip().lstrip("/") if isinstance(name, str) else "", hook_input, snap)


def typed_command(hook_input: dict) -> bool:
    """Whether the prompt is a command the user typed that may be a skill: Claude Code's own commands are never held."""
    return hook_input.get("hook_event_name") == "UserPromptExpansion" and hook_input.get("expansion_type") == "slash_command" \
        and isinstance(hook_input.get("command_name"), str) and hook_input.get("command_source") not in ("builtin", "bundled")


def typed(hook_input: dict, snap: settings.Snapshot) -> dict | None:
    """The UserPromptExpansion answer for a command the user typed: a skill typed that way runs with no tool call, so no
    Skill hook sees it. It is blocked only where its fork runs outside the limits the user set; typing it is a choice the
    session's own model doesn't limit. The reason is shown to the user, so it speaks to them."""
    name = hook_input.get("command_name")
    if not typed_command(hook_input):
        return None
    limited = bool(snap.options.cap or snap.options.floor)
    out = _check(name.strip(), hook_input, snap)  # also notes an `effort` the skill sets for the turn
    if not limited:
        return None
    reason = ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason")
    return {"decision": "block", "reason": _you(reason)} if reason else None


def _you(text: str) -> str:
    """A refusal written for the model, as the user reads it: "Ask the user to change X, or to change Y" becomes "Change X,
    or change Y", and what "the user set" is what you set."""
    text = re.sub(r"Ask the user to (\w)", lambda m: m.group(1).upper(), text)
    return text.replace(", or to ", ", or ").replace("the user set", "you set")


def _check(name: str, hook_input: dict, snap: settings.Snapshot) -> dict | None:
    options = snap.options
    if options.mode != "auto" or not name:
        return None
    limited = bool(options.cap or options.floor)
    if len(name) > 400:
        return _deny("the skill's name is over 400 characters, too long for the router to look up which model its "
                     "subagent runs on, so it can't run. Ask the user to change max_tier or min_tier in /config to run "
                     "it.") if limited else None
    label = cfg.plain(name, None)  # the name as the refusal shows it: never a control character
    skill, it = (f"the skill {label}", label) if label else ("the skill", "it")
    reg, bound = snap.registry, None
    facts = router.Facts(agent=name, tool_input={}, usable=[], runs=snap.runs, moved_by=snap.moved_by)
    mod = limited and session.mod_runs(hook_input.get("session_id"), snap.options)
    loaded = loaded_nested(hook_input) if limited and not mod else False
    try:
        files, cut, search = _files(name, snap.project, limited, None if limited else time.monotonic() + OPEN_SECONDS,
                                     limited, mod, loaded)
    except UnicodeError:
        files, cut, search = [], False, _Search()  # a name that no folder can hold
    read, agent_files = [], []
    for path, source, info in ((path, source, info) for path, source in files for info in _infos(path, search)):
        read.append(info)
        shown = settings.shown(path, snap.project) if source == "project" else \
            cfg.plain(f"{path.parent.name}/{path.name}", None) or "a skill file"
        if not info["sure"]:
            if limited:
                full = (source != "project" and cfg.plain(path.as_posix(), None)) or shown
                why = (f"the skill file {full}, whose name the router can't read, may be {skill}, and the router can't "
                       f"tell which model its subagent runs on, so {it} can't run" if path in search.guessed else
                       f"the skill file {full} can't be read here, so the router can't tell which model its subagent "
                       f"runs on, and {it} can't run")
                return _deny(f"{why}. Ask the user to fix the frontmatter of {full}, or to change max_tier or min_tier in "
                             "/config.")
            continue
        if not info["fork"]:
            continue
        if snap.unread and (limited or source == "project"):
            return _deny(router.unread_line(snap.unread, f"{skill} can't run", limited, snap.start))
        agent = info["agent"] or "general-purpose"
        managed = Path(settings.MANAGED_SETTINGS[0]).parent if settings.MANAGED_SETTINGS else None
        added, sure = _added(snap.project)
        # An agent file changed since the session started may not be what Claude Code runs; that matters under a limit.
        # A plugin agent's name may reach more than one file, and the router can't tell which Claude Code took.
        above = agents.above_project(agent, managed, _launch()[0], snap.project, limited)
        each = [(above, None, None)] if above else agents.find_each(
            agent, snap.project, every=True, added=added[:ADD_DIRS], listed=_beside(snap.project, limited)[:LISTED_DIRS],
            after=launch.started(os.environ.get("CLAUDE_PID")) if limited else None,
            first=_session_roots(agent, snap.project) if limited else ()) if sure or not limited else []
        for definition, file, root in each or [(agents.unseen(agent), None, None)]:
            if file is not None and root is not None:
                search.homes[file] = root
                agent_files.append(file)
            if agents.blind(definition):
                if limited and definition.get("unsure_arguments"):
                    return _deny(f"{skill} forks to an agent, and this session's launch arguments can't be read for sure, as "
                                 f"in a `--bg` session, so the router can't tell which agents they give it, and {it} can't run. "
                                 "Ask the user to run it with no max_tier or min_tier set in /config, or in a session started "
                                 "without --bg.")
                if limited:
                    who = f"the agent {cfg.plain(agent, None)}" if cfg.plain(agent, None) else "its agent"
                    return _deny(f"{skill} forks to {who}, which can't be found or read here, so the router can't tell "
                                 f"which model it runs on, and {it} can't run. Ask the user to add {who} or fix its file (and restart "
                                 f"Claude Code if the file changed after this session started), or to change max_tier or min_tier in /config.")
                continue
            # `model: inherit` on the skill is the session's model, ahead of the agent's own and the force variable.
            base = router.SESSION if info["inherits"] else router.claude_code_runs(
                reg, info["model"], {"name": agent, **definition}, options.subagent_model, options.force, frozenset(), None,
                frozenset(), facts)
            parent = spawn.shared(hook_input, snap)[0] if base == router.SESSION else None
            if base == router.SESSION and not info["inherits"]:
                base = router.explore_under_fable(reg, facts, options, {"name": agent, **definition}, parent, base)
                if base is None:
                    if limited:
                        return _deny(f"{skill} forks to the built-in Explore, and the router can't tell which model it runs on "
                                     f"from a Fable session on this provider, so it can't hold it to the max_tier or min_tier the "
                                     f"user set and {it} can't run. Ask the user to change max_tier or min_tier in /config.")
                    continue
            if base == router.SESSION:
                why = router.session_line(reg, facts, options, parent) if limited else ""
                if why:
                    return _deny(f"{skill} forks a subagent that runs on the session's model, {why}, so it can't run. Ask "
                                 f"the user to name a model or an agent in the skill ({shown}), or to change the session's model, "
                                 "or max_tier or min_tier in /config.")
                continue
            if base not in reg.models:
                if limited:
                    return _deny(f"{skill} forks a subagent on {cfg.plain(base, 'a model')}, which the registry can't "
                                 f"place, so it can't be held to the max_tier or min_tier the user set and {it} can't run. "
                                 f"Ask the user to change the model the skill or its agent names ({shown}), or max_tier or min_tier in /config.")
                continue
            where = router._bounds(reg, options, base)
            if not where and not limited and source == "project":
                bound = spawn.shared(hook_input, snap)[2] if bound is None else bound
                where = f"above the session's model ({bound}), the most a project's skill runs on with no max_tier set" \
                    if bound and reg.stronger(base, bound) else ""
            if where:
                named = _named(info, definition, options)
                moved = router._moved_text(reg, facts, named)
                then = (f", or to type {'/' + label if label else 'its command'} to run it as written, which skips this check"
                        if not limited else
                        " (a skill call has no model to raise)" if where.startswith("below") else "")
                return _deny(f"{skill} forks a subagent on {cfg.plain(named, None) or base if moved else base}{moved}, "
                             f"{where}, so it can't run. Ask the user to change the model the skill or its agent names "
                             f"({shown}), or max_tier or min_tier in /config{then}.")
    if limited and not mod:
        seen = [*(path for path, _ in files), *agent_files]
        unheld = _beside_own(name, skill, it, seen, search, snap.project) \
            if _plugin_style(name) and name.partition(":")[0] == cfg.PLUGIN_NAME else \
            _unheld(name, skill, it, seen, search, snap.project)
        if unheld:
            return _deny(unheld)
    deep = [path for path, why in settings.unread_files(snap.project, ["local"], snap.read) if why == settings.DEEP] \
        if limited and not read else []
    if deep:
        return _deny(f"no file of {skill} was found, and {settings.shown(deep[0], snap.project)} can't be read ({settings.DEEP}), so "
                     f"the router can't tell whether a folder it lists in additionalDirectories holds one, and {it} can't run. "
                     "Ask the user to fix the file.")
    if cut and limited:
        many = len(_added(snap.project)[0]) > ADD_DIRS
        listed = not many and len(_beside(snap.project, limited)) > LISTED_DIRS
        # Claude Code keeps the folders listed when it started, so this lasts until it restarts.
        why = f" (the session names more than {ADD_DIRS} --add-dir folders, and the router searches {ADD_DIRS})" if many else \
            (f" (settings.local.json listed more than {LISTED_DIRS} folders in additionalDirectories when Claude Code "
             f"started, and the router searches {LISTED_DIRS})") if listed else ""
        fix = f"start Claude Code with {ADD_DIRS} --add-dir folders or fewer" if many else \
            f"list {LISTED_DIRS} folders or fewer if the file still lists more, and restart Claude Code" if listed else \
            "have git ignore the repository's large folders" + (
                ", list fewer folders in settings.local.json" if _beside(snap.project, limited) else "")
        return _deny(f"the search for {skill} stopped before it had looked in every folder{why}, so the router can't "
                     f"tell whether a skill of that name in a folder it didn't reach forks a subagent onto a model "
                     f"outside the max_tier or min_tier the user set, and {it} can't run. Ask the user to {fix}, or to "
                     "change max_tier or min_tier in /config.")
    levels = {info["effort"] for info in read}
    if (read and not cut and len(levels) == 1 and None not in levels and all(i["sure"] and not i["fork"] for i in read)
            and not hook_input.get("agent_id")):
        session.note_turn(hook_input, levels.pop())
    return None


def _named(info: dict, definition: dict, options: settings.Settings) -> str | None:
    """The model name Claude Code takes for the fork before any setting moves it, for the refusal's text."""
    variable = options.subagent_model
    return variable if options.force else info["model"] or definition.get("model") or variable


def _deny(text: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": f"Model Router: {text}"}}


def _safe(segment: str) -> bool:
    return segment not in ("", ".", "..") and not any(c in segment for c in "/\\\0")


def _subdirs(folder: Path, search: _Search) -> list[os.DirEntry]:
    """The folders in a folder, by name, at most SCAN_ENTRIES of them (files aren't counted); none where it can't be
    listed."""
    found: list[os.DirEntry] = []
    try:
        with os.scandir(folder) as listing:
            for entry in listing:
                # Telling where a link leads, to a folder or a file, may follow a long chain of links.
                if _linked(entry) and not search.pay(LINK_WORK):
                    break
                if not _isdir(entry):
                    continue
                if len(found) >= SCAN_ENTRIES:
                    search.cut = True
                    break
                found.append(entry)
    except (OSError, ValueError):
        return []
    return sorted(found, key=lambda e: e.name)


def _isdir(entry: os.DirEntry) -> bool:
    try:
        return entry.is_dir()
    except OSError:
        return False


def _same(a: str | None, b: str) -> bool:
    """Whether two names are one: Claude Code's names keep their case."""
    return (a or "") == b


def _tail(name: str | None) -> str:
    """A skill's name without the plugin that Claude Code puts before it: what follows the last colon."""
    return (name or "").rsplit(":", 1)[-1]


def _dashed(name: str) -> str:
    """A plugin's skill folder as Claude Code names its skill, with each run of dashes as one."""
    return re.sub(r"[^A-Za-z0-9_]+", "-", name)


def _called(own: str | None, name: str) -> bool:
    """Whether a plugin's skill whose folder or `name` is `own` is called `name`, as written or with dashes."""
    return _same(own, name) or bool(own) and _same(_dashed(own), re.sub("-+", "-", name))


def _in_skills(root: Path, leaf: str, source: str, search: _Search, whole: str | None = None) -> list[Found]:
    """The skill files in the folders of a skills folder whose folder name or `name` (or its part after a colon) is `leaf`;
    with `whole`, only those whose folder name or `name` is that, with its colon. A `name` this reader can't tell matches
    only where the search is `unsure`."""
    found: list[Found] = []
    seen: set[Path] = set()
    most = SKILL_BYTES if source in ("project", "user") else FILE_BYTES
    search.listed(root, "skills")
    if whole is None and _safe(leaf) and os.path.lexists(root / leaf / "SKILL.md"):
        seen.add(root / leaf / "SKILL.md")  # by name, so a folder listing cut short can't hide it
        found.append((root / leaf / "SKILL.md", source))
    for entry in _subdirs(root, search):
        if not search.pay(1000):
            break
        path = Path(entry.path) / "SKILL.md"
        if path in seen or not os.path.lexists(path):
            continue
        if _same(entry.name, whole or leaf) or source == "plugin" and _called(entry.name, whole or leaf):
            found.append((path, source))
        elif search.spend("files"):
            info = _read(path, search)
            if _named_as(path, info, leaf, whole, search):
                found.append((path, source))
        else:
            break
    return [(path, where) for path, where in found if _loads(path, most, source, search)]


def _in_folder(folder: Path, leaf: str, source: str, search: _Search, whole: str | None = None,
               names: Iterable[str] = ()) -> list[Found]:
    """The skill file that sits in `folder` itself, a skill folder a plugin's manifest names or the plugin's own, when
    `leaf` is its folder name, its `name` or one of `names`."""
    path = folder / "SKILL.md"
    if not os.path.lexists(path):
        return []
    if not any(_called(own, whole or leaf) for own in (folder.name, *names)):
        if not search.spend("files"):
            return []
        info = _read(path, search)
        if not (_named_as(path, info, leaf, whole, search) or _called(info["name"], whole or leaf)):
            return []
    return [(path, source)] if _loads(path, FILE_BYTES, source, search) else []


def _named_as(path: Path, info: dict, leaf: str, whole: str | None, search: _Search) -> bool:
    if not info["name_sure"]:
        if search.unsure:
            search.guessed.add(path)
        return search.unsure
    return _same(info["name"], whole) if whole is not None else _same(_tail(info["name"]), leaf)


def _commands(root: Path, prefix: list[str], leaf: str, source: str, search: _Search) -> list[Found]:
    """The command files of a commands folder that a name of these parts may be: each part is a folder, but the last ones
    may be one file name that holds colons, which Windows doesn't allow."""
    found = []
    for i in range(len(prefix) if os.name == "nt" else 0, len(prefix) + 1):
        below = [segment for part in prefix[:i] for segment in part.split("/")]
        found += _in_commands(root, below, ":".join([*prefix[i:], leaf]), source, search)
    return found


def _skill_in(folder: str | Path) -> list[Path]:
    """The skill file of a folder, whatever the case of its name."""
    try:
        with os.scandir(folder) as listing:
            return [Path(entry.path) for entry in listing if entry.name.lower() == "skill.md"][:1]
    except (OSError, ValueError):
        return []


def _in_commands(root: Path, below: list[str], leaf: str, source: str, search: _Search) -> list[Found]:
    """The command file `leaf`.md in a commands folder, or in the folder below it that `below` names, and the SKILL.md of a
    folder `leaf` there, which Claude Code loads by its folder's name (measured on 2.1.351)."""
    if not all(map(_safe, below)):
        return []
    folder, want = root.joinpath(*below), f"{leaf}.md"
    found = _skill_in(root) if not below and _same(root.name, leaf) else []
    # A project or personal command goes by its file's path; a plugin's may also go by its `name`.
    search.listed(folder, "plugin") if source == "plugin" else search.listed(folder, "commands", leaf)
    try:
        if _safe(leaf):
            found += ([folder / want] if os.path.isfile(folder / want) else []) + _skill_in(folder / leaf)
        kept = [path for path in found if _loads(path, FILE_BYTES, source, search)]
        if kept:
            return [(path, source) for path in kept]
        found = []
        with os.scandir(folder) as listing:
            folders = 0
            for entry in listing:
                if _same(entry.name[:-3], leaf) and entry.name[-3:].lower() == ".md" and not _isdir(entry) \
                        and _loads(Path(entry.path), FILE_BYTES, source, search):
                    return [(Path(entry.path), source)]
                if _same(entry.name, leaf):
                    found += _skill_in(entry.path)
                folders += entry.is_dir(follow_symlinks=False)
                if folders > SCAN_ENTRIES:
                    search.cut = True
                    break
    except (OSError, ValueError):
        pass
    return [(path, source) for path in found if _loads(path, FILE_BYTES, source, search)]


def _nested(folders: list[Path], search: _Search, added: list[Path]) -> list[Path]:
    """The .claude/skills folders below the project's repository, which Claude Code loads once it works on a file there,
    in the folders git doesn't ignore; none below a folder that is the user's home or a filesystem root. A `.claude` of
    any case, and a folder or `.claude` that is a link, count, as they do for Claude Code; each linked folder is walked
    once."""
    top = [f for f in [*folders, *added] if not any(other in f.parents for other in [*folders, *added])]
    home = cfg._home()
    roots = [f for f in top if f != f.parent and f.resolve() != home]
    found, queue, seen = [], deque((f, _Ignore(f), False) for f in roots), {agents._identity(f) for f in roots}
    while queue and search.spend("dirs"):
        folder, ignore, beyond = queue.popleft()
        for entry in _subdirs(folder, search):
            path, link, name = Path(entry.path), _linked(entry), entry.name.lower()
            ignore.spent += 1000  # each folder listed, whatever the rules
            # Below a link git sees nothing, so nothing there is skipped.
            kept = name != ".git" and (beyond or not ignore.skips(path, link))
            if not search.charge(ignore):
                return _distinct([p for p in found if p.parent.parent not in folders and p.parent.parent not in added], search)
            if kept and name == ".claude":
                found.append(path / "skills")
            if kept and link:
                real = agents._identity(path)
                if real is None:
                    continue
                if real not in seen:
                    seen.add(real)
                    queue.append((path, ignore, True))
            elif kept:
                queue.append((path, ignore, beyond))
    return _distinct([p for p in found if p.parent.parent not in folders and p.parent.parent not in added], search)


def _distinct(paths: list[Path], search: _Search) -> list[Path]:
    """The skills folders that exist, each once however many links lead to it."""
    kept, ids = [], set()
    for path in paths:
        if not search.pay(1000):
            break
        real = agents._identity(path)
        if real is not None and real not in ids:
            ids.add(real)
            kept.append(path)
    return kept


class Loads:
    """What a Claude Code process wrote to its session's transcripts after it started about skills it loaded past the
    folders it read at the start: `entries`, each nested skills folder it loaded skills from, with when it first loaded
    each skill folder in it; `moved`, the folder the last /cd moved the session to, and when; `after`, the names the first
    full skill list after that /cd gave; `offered`, the names the last full skill list gave; `open`, a call that reads or
    writes a file whose load, if any, may not be written yet; `over`, more nested folders loaded than are kept; `why`,
    "transcript" or "start" where the transcript or the process's start time can't be read, so none of it is known."""
    __slots__ = ("entries", "moved", "after", "offered", "open", "over", "why")

    def __init__(self, entries: dict[str, dict[str, float]] | None = None, moved: tuple[Path, float] | None = None,
                 after: frozenset[str] | None = None, offered: frozenset[str] | None = None, open: bool = False,
                 over: bool = False, why: str = "") -> None:
        self.entries, self.moved, self.after, self.offered = entries or {}, moved, after, offered
        self.open, self.over, self.why = open, over, why


def loaded_nested(hook_input: dict) -> Loads:
    """What this Claude Code process loaded after its start, as it writes it to the session's transcript and its
    subagents' own, with `why` set where that can't be told: a transcript that can't be read (as with
    --no-session-persistence), or no start time. Claude Code names the transcript in every hook it runs, so input with
    none is no session's. Claude Code keeps running a loaded copy after its folder changes or goes, and drops what it
    loaded at a /clear, which starts a new session, so loads count per process and session. Each file is read from where
    the last look stopped."""
    named = hook_input.get("transcript_path")
    if named is None:
        return Loads()
    if not isinstance(named, str) or not named or "\0" in named:
        return Loads(why="transcript")
    main = Path(os.path.expanduser(named))
    pid = os.environ.get("CLAUDE_PID")
    began, key = launch.started(pid), launch.start_key(pid)
    if began is None or key is None:
        return Loads(why="start")

    def look() -> dict | None:
        out: list = [None]

        def change(entry: dict) -> None:
            if entry.get("scope") != main.stem:
                entry.clear()
                entry["scope"] = main.stem
            out[0] = _scan_all(main, began, entry)
        if store.mutate_entry(LOADS, key, change, max_age=7 * 86400) != "saved" and out[0] is None:
            entry: dict = {"scope": main.stem}
            out[0] = _scan_all(main, began, entry)
        return out[0]
    kept = cfg._kept(("nested loads", named), look)
    if kept is None:
        return Loads(why="transcript")
    moved = kept.get("moved")
    return Loads({folder: dict(names) for folder, names in kept["loads"].items()},
                 (Path(moved[0]), moved[1]) if moved else None,
                 frozenset(kept["after"]) if kept.get("after") is not None else None,
                 frozenset(kept["offered"]) if kept.get("offered") is not None else None,
                 any(kept["open"].values()), bool(kept.get("over")))


def _scan_all(main: Path, began: float, entry: dict) -> dict | None:
    """Reads what each of the session's transcripts added since the last look into `entry`; None where the session's own
    can't be read."""
    for name in ("seen", "open", "loads"):
        entry[name] = entry.get(name) if isinstance(entry.get(name), dict) else {}
    paths = _transcripts(main)
    for path in paths:
        own = "main" if path == main else f"sub/{path.name}"
        if not _scan(path, own, own == "main", began, entry) and own == "main":
            return None
    keep = {"main", *(f"sub/{path.name}" for path in paths[1:])}
    for name in ("seen", "open"):
        entry[name] = {k: v for k, v in entry[name].items() if k in keep}
    return entry


def _scan(path: Path, own: str, main: bool, began: float, entry: dict) -> bool:
    """Reads one transcript from where the last look stopped, or from its start where it was written again; False where
    it can't be read."""
    seen = entry["seen"].get(own)
    offset, mark, stamp = (seen if isinstance(seen, list) and len(seen) == 3 and all(isinstance(v, int) for v in seen)
                           else (0, 0, 0))
    try:
        held = os.stat(path)
        if held.st_size == offset and held.st_mtime_ns == stamp:
            return True
        with open(path, "rb") as fh:
            size = os.fstat(fh.fileno()).st_size
            if size < offset or offset and _mark(fh, offset) != mark:
                if main:
                    scope = entry.get("scope")
                    entry.clear()
                    entry.update(scope=scope, seen={}, open={}, loads={})
                offset = 0
                entry["open"].pop(own, None)
            if size == offset:
                entry["seen"][own] = [offset, mark, held.st_mtime_ns]
                return True
            fh.seek(offset)
            open_ids = set(entry["open"].get(own) or ())
            done = offset
            for block, done in _blocks(fh, offset):
                _take(block, main, began, entry, open_ids)
            entry["open"][own] = sorted(open_ids)
            entry["seen"][own] = [done, _mark(fh, done), held.st_mtime_ns]
    except (OSError, ValueError):
        return False
    return True


def _mark(fh, offset: int) -> int:
    """A check of the bytes just before `offset`, to tell a file written again to the same length."""
    fh.seek(max(0, offset - 64))
    return zlib.crc32(fh.read(min(offset, 64)))


def _blocks(fh, offset: int) -> Iterator[tuple[bytes | None, int]]:
    """Whole lines read from `fh` in blocks, each with where it ends; None in place of a line longer than LINE_MAX, which
    is skipped. A line not yet ended is left for the next look."""
    parts: list[bytes] = []
    size, skip, at = 0, False, offset
    while chunk := fh.read(LOAD_CHUNK):
        start, at = at, at + len(chunk)
        first = chunk.find(b"\n")
        if first < 0:
            size += len(chunk)
            skip = skip or size > LINE_MAX
            parts = [] if skip else [*parts, chunk]
            continue
        yield (None if skip else b"".join([*parts, chunk[:first + 1]])), start + first + 1
        end = chunk.rfind(b"\n") + 1
        if end > first + 1:
            yield chunk[first + 1:end], start + end
        parts, size, skip = ([chunk[end:]] if end < len(chunk) else []), len(chunk) - end, False


def _line(block: bytes, at: int) -> tuple[bytes, int]:
    start, stop = block.rfind(b"\n", 0, at) + 1, block.find(b"\n", at)
    stop = len(block) if stop < 0 else stop
    return block[start:stop], stop


def _take(block: bytes | None, main: bool, began: float, entry: dict, open_ids: set[str]) -> None:
    """Adds what one block of whole lines says: the nested skills folders loaded, the /cd moves and full skill lists of
    the session's own transcript, and the calls that read or write a file since the last request to the model, whose
    load is written only after the call."""
    if block is None:
        open_ids.add("?")  # a line too long to read may be such a call
        return
    loads = entry["loads"]
    at = block.find(LOAD_MARK)
    while at >= 0:
        raw, stop = _line(block, at)
        load = _load(raw, began)
        if load is not None:
            folder, names, when = load
            if folder in loads or len(loads) < LOADS_KEPT:
                kept = loads.setdefault(folder, {})
                for name in names:
                    kept[name] = min(kept.get(name, when), when)
            else:
                entry["over"] = True
        at = block.find(LOAD_MARK, stop)
    if main:
        marks = list(_all(block, MOVED))
        # Past the first full list, only one after a /cd adds anything, so a block with no /cd skips the search.
        if marks or entry.get("offered") is None or entry.get("moved") and entry.get("after") is None:
            marks = sorted([*marks, *_all(block, LISTING)])
        stop = -1
        for at in marks:
            if at < stop:
                continue
            raw, stop = _line(block, at)
            _listing_or_move(raw, began, entry)
    at = block.rfind(b"\n" + REQUEST) + 1 or (0 if block.startswith(REQUEST) else -1)
    if at >= 0:
        open_ids.clear()
    region = block[_line(block, at)[1]:] if at >= 0 else block
    stop = -1
    for match in FILE_CALL.finditer(region):
        if match.start() < stop:
            continue
        raw, stop = _line(region, match.start())
        open_ids.update(_file_calls(raw))
    if not main:  # a subagent stopped mid-call has the call's result written, and no request after it
        for call in [call for call in open_ids if call != "?"]:
            if b'"tool_use_id":"%s"' % call.encode() in region:
                open_ids.discard(call)


def _all(block: bytes, mark: bytes) -> Iterator[int]:
    at = block.find(mark)
    while at >= 0:
        yield at
        at = block.find(mark, at + len(mark))


def _file_calls(raw: bytes) -> list[str]:
    """The ids of the calls in an assistant row that read or write a file."""
    try:
        row = store.loads(raw)
        blocks = row["message"]["content"] if row.get("type") == "assistant" else []
    except (ValueError, KeyError, TypeError, AttributeError):
        return ["?"]
    return [str(b.get("id")) for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"
            and b.get("name") in FILE_TOOLS] if isinstance(blocks, list) else []


def _listing_or_move(raw: bytes, began: float, entry: dict) -> None:
    """Keeps a /cd's folder and time, and the names a full skill list written after the start gives."""
    try:
        row = store.loads(raw)
        at = transcript.time_of(str(row["timestamp"]))
    except (ValueError, KeyError, TypeError, AttributeError):
        return
    if not isinstance(row, dict) or at < began - 0.05:
        return
    attachment = row.get("attachment")
    if isinstance(attachment, dict) and attachment.get("type") == "skill_listing" and attachment.get("isInitial") is True:
        names = sorted({n for n in attachment.get("names") or () if isinstance(n, str)}) \
            if isinstance(attachment.get("names"), list) else []
        entry["offered"] = names
        if entry.get("moved") and entry.get("after") is None:
            entry["after"] = names
        return
    content = row.get("content")
    if row.get("type") == "system" and row.get("subtype") == "local_command" and isinstance(content, str):
        found = re.match(r"<local-command-stdout>Moved to \x1b\[1m(.+?)\x1b\[22m", content)
        if found and os.path.isabs(found.group(1)) and "\0" not in found.group(1):
            entry.update(moved=[found.group(1), at], after=None)


def _transcripts(main: Path) -> list[Path]:
    """The session's transcript and its subagents' transcripts beside it."""
    try:
        subs = sorted(p for p in (main.parent / main.stem / "subagents").iterdir() if p.suffix == ".jsonl")
    except (OSError, ValueError):
        subs = []
    return [main, *subs]


def _load(raw: bytes, began: float) -> tuple[str, list[str], float] | None:
    """The folder, its skill folders' names and the time of a load Claude Code wrote at or after `began`, else None.
    Claude Code names a skill `dir:skill` where another skill has its name, so the folder's name is the part after the
    last colon."""
    try:
        row = store.loads(raw)
        attachment = row["attachment"]
        folder, names = attachment["skillDir"], attachment["skillNames"]
        at = transcript.time_of(str(row["timestamp"]))
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    if attachment.get("type") != "dynamic_skill" or not isinstance(folder, str) or not os.path.isabs(folder) \
            or "\0" in folder or not isinstance(names, list) or at < began - 0.05:
        return None
    return folder, sorted({name.rpartition(":")[2] for name in names if isinstance(name, str) and name}), at


def _intact(entry: Path, at: float, start: Path) -> bool:
    """Whether the skill folder `entry` still holds the copy Claude Code loaded at `at`: its SKILL.md unchanged since, and
    no folder on the way to it from the start folder (from its package's parent outside it) moved into place since,
    which shows as that folder's status change time and its parent's write time both after the load."""
    at += 0.002  # a transcript's times are in milliseconds
    try:
        own = os.stat(entry / "SKILL.md")
        if WRITE_TIMES:
            return own.st_mtime <= at and all(os.stat(step).st_mtime <= at for step in (entry, entry.parent))
        if own.st_ctime > at:
            return False
        stop = start if start in entry.parents else entry.parents[3]
        for step in (entry, *entry.parents):
            if step == stop or step == step.parent:
                break
            if os.lstat(step).st_ctime > at and os.stat(step.parent).st_mtime > at:
                return False
    except (OSError, IndexError, ValueError):
        return False
    return True


def _chain_intact(folder: Path, at: float, names: tuple[str, ...], after: frozenset[str] | None, start: Path) -> bool:
    """Whether a folder on the way to where a /cd at `at` moved the session still holds what Claude Code loaded from it
    then. A folder with no .claude that changed since counts where no full skill list came after the /cd, or one did and
    gave the name."""
    skills, slack = folder / ".claude" / "skills", at + 0.002
    try:
        if os.path.isdir(skills):
            if os.stat(skills).st_mtime > slack:
                return False
            with os.scandir(skills) as entries:
                kept = [Path(e.path) for e in itertools.islice(entries, SCAN_ENTRIES)]
            return all(_intact(path, at, start) for path in kept if os.path.lexists(path / "SKILL.md"))
        if os.path.lexists(folder / ".claude"):
            return os.stat(folder / ".claude").st_mtime <= slack
        return os.stat(folder).st_mtime <= slack or after is not None and not any(name in after for name in names)
    except OSError:
        return False


def _moved_folders(loads: Loads, start: Path) -> list[Path] | None:
    """The folders from below the start folder down to where a /cd moved the session, which Claude Code loads skills
    from as a project's; None where it moved out of the start folder."""
    if not loads.moved:
        return []
    for place, top in ((loads.moved[0], start), (Path(os.path.realpath(loads.moved[0])), Path(os.path.realpath(start)))):
        if place == top or top in place.parents:
            steps = place.relative_to(top).parts
            return [start.joinpath(*steps[:i]) for i in range(1, len(steps) + 1)]
    return None


def _recorded(loads: Loads, below: list[str], leaf: str, search: _Search, found: list[Found], project: Path,
              whole: str | None = None) -> None:
    """Adds each skill of the name in a nested folder Claude Code loaded skills from, or in a folder on the way to where
    a /cd moved the session, at the path the name gives where it gives one, where the search didn't list it already. A
    path is matched by its end, so a start folder reached through a link matches too."""
    tail, listed = (*below, ".claude", "skills"), set(search.looked)
    folders = [*map(Path, loads.entries), *(f / ".claude" / "skills" for f in _moved_folders(loads, _start(project)) or ())]
    for folder in dict.fromkeys(folders):
        if below and folder.parts[-len(tail):] != tail or folder in listed:
            continue
        found += [hit for hit in _in_skills(folder, leaf, "project", search, whole) if hit not in found]


def _rows(name: str, leaf: str, below: list[str], loads: Loads, search: _Search, project: Path) -> None:
    """Keeps in `search` why the transcript can't vouch that every copy of the name Claude Code may run from what it
    loaded after its start is one the search read: `untold` where it can't tell what was loaded, and `gone` for each
    folder a loaded copy came from that changed since. A name that gives a path looks only at that path."""
    if loads.why or loads.open or loads.over:
        search.untold = loads.why or ("open" if loads.open else "over")
        return
    tail, start = (*below, ".claude", "skills"), _start(project)  # a hook's cwd follows a cd or /cd
    for folder, entries in loads.entries.items():
        path = Path(folder)
        if below and path.parts[-len(tail):] != tail:
            continue
        if not all(_intact(path / entry, at, start) for entry, at in entries.items()):
            search.gone.append(path)
    moved = _moved_folders(loads, start)
    if moved is None:
        search.untold = "outside"
        return
    for folder in moved:
        skills = folder / ".claude" / "skills"
        if below and skills.parts[-len(tail):] != tail:
            continue
        if not _chain_intact(folder, loads.moved[1], (name, leaf), loads.after, start):
            search.gone.append(skills)


def _linked(entry: os.DirEntry) -> bool:
    """A symlink, or on Windows a junction, which `is_symlink` reads as a plain folder."""
    return entry.is_symlink() or (os.name == "nt" and store.junction(entry))


def _launch() -> tuple[list[str] | None, list[tuple[str, str | None]], bool]:
    """The session's launch arguments and how `launch.options` reads them, read once in a hook run."""
    def read() -> tuple[list[str] | None, list[tuple[str, str | None]], bool]:
        argv = launch.argv(os.environ.get("CLAUDE_PID"))
        return (argv, *launch.options(argv))
    return cfg._kept(("launch", os.environ.get("CLAUDE_PID")), read)


def _start(project: Path) -> Path:
    """The folder Claude Code started in: CLAUDE_PROJECT_DIR, else `project`."""
    session = os.environ.get("CLAUDE_PROJECT_DIR")
    return Path(session) if session else project


def _outside(folders: list[Path], project: Path) -> list[Path]:
    """`folders` but those below the start folder. Claude Code loads a folder below it only as a nested one, after work
    there, though a `cd` moved the hook's cwd into it; a `/cd` elsewhere loads that folder's chain too."""
    start = _start(project)
    return [folder for folder in folders if start not in folder.parents]


def _added(project: Path) -> tuple[list[Path], bool]:
    """The folders the session was started with `--add-dir` for, which Claude Code loads skills from, and whether they
    are known for sure. Where the arguments weren't read for sure, every argument that may be such a folder; a relative
    one in a session `--worktree` moved is placed in the worktree, which may not be where Claude Code found it. Empty
    where the arguments can't be read, and a folder added later with /add-dir isn't seen."""
    argv, parsed, sure = _launch()
    values = [value for option, value in parsed if option == "--add-dir"] if sure else launch.mentions(argv, "--add-dir")
    sure = sure or not argv
    found: list[Path] = []
    for value in values:
        if value:
            path = Path(os.path.expanduser(value))
            sure = sure and (path.is_absolute() or not launch.moved(parsed))
            found.append(path if path.is_absolute() else Path(os.environ.get("CLAUDE_PROJECT_DIR") or project) / path)
    return list(dict.fromkeys(found)), sure


def listed_folders(project: Path, limited: bool = False) -> list[Path]:
    """The folders with a `.claude` that a settings.local.json lists. Measured on Claude Code 2.1.350 and 2.1.351: one loads its skills,
    commands and agents where it is trusted and git doesn't track that file, and none nested below it. Neither condition is
    checked here, so a folder here is only maybe loaded. `limited` adds the folders listed when the session started, which
    Claude Code keeps."""
    def find() -> list[Path]:
        starts = dict.fromkeys((os.environ.get("CLAUDE_PROJECT_DIR") or str(project), str(project)))
        names = dict.fromkeys(name.strip(cfg._JS_SPACE) for name in settings.listed_folders(project) if "\0" not in name)
        # A repository can commit the file, and on Windows a look at a share's path would connect to its server.
        paths = dict.fromkeys(os.path.normpath(os.path.join(start, os.path.expanduser(name))) for name in names for start in starts
                              if name and os.path.splitdrive(name)[0][:1] not in ("\\", "/"))
        return [Path(path) for path in paths if os.path.isdir(os.path.join(path, ".claude"))]
    now = cfg._kept(("listed", project, os.environ.get("CLAUDE_PROJECT_DIR")), find)
    return list(dict.fromkeys([*now, *(agents.recorded_listed() if limited else ())]))


def _beside(project: Path, limited: bool) -> list[Path]:
    """The listed folders that are not `--add-dir` ones."""
    known = {os.path.normpath(folder) for folder in _added(project)[0]}
    return [folder for folder in listed_folders(project, limited) if str(folder) not in known]


def added_folders(project: Path) -> list[Path]:
    """The folders that may be `--add-dir` ones, the first ADD_DIRS of them."""
    return _added(project)[0][:ADD_DIRS]


def _ends_in(folder: Path, name: str) -> bool:
    """Whether `name` is the folder's own name, or its last ones joined by `/`, as given or through its links."""
    tail = name.casefold().split("/")
    try:
        return any([part.casefold() for part in Path(path).parts[-len(tail):]] == tail
                   for path in (os.path.normpath(folder), os.path.realpath(folder)))
    except (OSError, ValueError):  # a NUL in the folder
        return False


def _plugin_roots(only: str, limited: bool = False) -> list[Path]:
    """This plugin's folder, or each installed plugin's that `only` names, from Claude Code's install record. Under a
    limit that is also one whose manifest gives it the name, which can differ from its marketplace's."""
    if only == cfg.PLUGIN_NAME:
        return [cfg.PLUGIN_ROOT]
    roots = agents.installed_roots(only)
    if limited:
        roots += [root for root in agents.installed_roots() if agents.manifest(root).get("name") == only]
    return list(dict.fromkeys(roots))


def _starts(name: str, own: str) -> bool:
    """Whether `name` calls into the plugin called `own`, whose name may hold a colon."""
    return len(name) > len(own) + 1 and name[len(own)] == ":" and _same(name[:len(own)], own)


def _plugin_matches(name: str, limited: bool, project: Path) -> list[tuple[Path, str, str]]:
    """Each plugin a colon name may call a skill or command of: its folder, the rest of the name past the plugin's, and
    where it comes from. A session's plugin replaces an installed one of its name, but both are searched."""
    first, _, rest = name.partition(":")
    found = [(root, rest, "plugin") for root in _plugin_roots(first, limited)]
    if first == cfg.PLUGIN_NAME:
        return found
    named = [(root, names, "project") for root, names in _project_plugins(project)[0]]
    named += [(root, names, "plugin") for root, names in _unrecorded(project)[0]] if limited else []
    found += [(root, name[len(own) + 1:], source) for root, names, source in named for own in names if _starts(name, own)]
    return list(dict.fromkeys(found))


def _session_roots(name: str, project: Path) -> list[Path]:
    """The folders of the plugins with no install record that a colon name may call into, for its agent."""
    return list(dict.fromkeys(root for root, names in [*_project_plugins(project)[0], *_unrecorded(project)[0]]
                              for own in names if ":" in name and _starts(name, own)))


SESSION_FLAGS = ("--plugin-dir", "--plugin-dir-no-mcp")
# What the refusal says of a plugin the router can't read, and how the user can let the skill run.
UNREAD_PLUGINS = {
    "url": ("it loads one from --plugin-url, which the router doesn't fetch", "start the session without --plugin-url"),
    "archive": ("it loads one from an archive, which the router doesn't unpack",
                "load that plugin from its folder rather than an archive"),
    "moved": ("it names a relative --plugin-dir, and the session may have moved from the folder Claude Code read it from",
              "give --plugin-dir an absolute path"),
    "many": (f"it loads plugins from more than {PLUGIN_DIRS} folders", "load plugins from fewer folders"),
    "big": (f"a folder it loads plugins from holds more than {SCAN_ENTRIES} folders",
            "load plugins from a folder that holds fewer"),
    "skills": (f"a skills folder holds more than {SCAN_ENTRIES} folders, and any may be a plugin",
               "keep fewer folders in that skills folder"),
    "synced": (f"the plugins synced from claude.ai are more than {SCAN_ENTRIES}", "turn off plugins on claude.ai"),
}
MOD = "and the router can't confirm that its mod, which holds every subagent to the limits, runs in this session"
# These checks count from when the Claude Code process started, so a /clear doesn't end them.
RESTART = "Ask the user to restart Claude Code, or to change max_tier or min_tier in /config."
LET_MOD = "let Model Router's mod run (an organization's allowManagedModsOnly stops it)"


def _plugin_style(name: str) -> bool:
    """Whether a skill name may be a plugin's: a colon after a first part that is no folder path."""
    first, colon, _ = name.partition(":")
    return bool(colon and first and "/" not in first)


def _unrecorded(project: Path) -> tuple[list[tuple[Path, list[str]]], set[str]]:
    """The plugins Claude Code loads with no install record, each with the name it goes by, and why some may be unread:
    the keys of UNREAD_PLUGINS, and "unsure", "stdin" or "gone" for those only the mod can hold."""
    return _plugin_sources(project)[:2]


def _session_folders(project: Path) -> list[Path]:
    """The folders this session loads plugins from with no install record: each it names, and the synced ones."""
    return _plugin_sources(project)[2]


def _plugin_sources(project: Path) -> tuple[list[tuple[Path, list[str]]], set[str], list[Path]]:
    key = ("unrecorded", project, *(os.environ.get(v) for v in ("CLAUDE_PID", "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_PLUGIN_DIRS")),
           store.claude_home())
    return cfg._kept(key, lambda: _find_unrecorded(project))


def _was_there(path: Path, began: float | None) -> bool:
    """Whether a folder that is missing may have been there when Claude Code started: where the start is unknown, or
    where the nearest folder above it that is there changed since."""
    if began is None:
        return True
    above = next((folder for folder in path.parents if os.path.lexists(folder)), None)
    return above is None or _since([above], began)


def _find_unrecorded(project: Path) -> tuple[list[tuple[Path, list[str]]], set[str], list[Path]]:
    """Measured on Claude Code 2.1.351: `--plugin-dir` and `--plugin-dir-no-mcp` take one folder each, a relative one
    read from where the session started, and `CLAUDE_CODE_PLUGIN_DIRS` lists folders as the platform lists paths, absolute
    or starting with `~`, skipping the rest. A path is read as Node resolves it, `..` and all, and links keep their names.
    A folder that is no plugin loads each folder in it with a manifest, and a plugin goes by its manifest's name, else its
    folder's. A plugin with a manifest in the user's skills folder loads too. Unmeasured, since it needs a claude.ai
    account, the plugins synced into `plugins/synced/<account>/` are searched as well. A stream-json input can add more
    with a `reload_plugins` or `initialize` request, which the router can't see."""
    argv, parsed, sure = _launch()
    why = {"unsure"} if argv and not sure else set()
    why |= {"stdin"} if _over_input()[0] else set()
    if any(option == "--plugin-url" for option, _ in parsed) or not sure and launch.mentions(argv, "--plugin-url"):
        why.add("url")
    values = [value for option, value in parsed if option in SESSION_FLAGS] if sure else \
        [value for flag in SESSION_FLAGS for value in launch.mentions(argv, flag)]
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or project)
    began = launch.started(os.environ.get("CLAUDE_PID"))
    named: list[Path] = []
    for value in (value for value in values if value and "\0" not in value):
        path = Path(value)
        if not path.is_absolute() and launch.moved(parsed):
            why.add("moved")
        path = Path(os.path.normpath(path if path.is_absolute() else start / path))
        # Gone since the start, so what Claude Code loaded from it can't be read.
        if sure and not os.path.exists(path) and _was_there(path, began):
            why.add("gone")
        named.append(path)
    listed = os.environ.get("CLAUDE_CODE_PLUGIN_DIRS", "")
    for entry in listed.split(os.pathsep) if "\0" not in listed else ():
        entry = os.path.expanduser(entry.strip(cfg._JS_SPACE))
        if os.name == "nt" and entry[:1] in ("\\", "/") and not os.path.splitdrive(entry)[0]:
            entry = os.path.splitdrive(str(start))[0] + entry  # Node reads a rooted path as on the start folder's drive
        if entry and os.path.isabs(entry):
            named.append(Path(os.path.normpath(entry)))
            if not os.path.exists(entry) and _was_there(named[-1], began):
                why.add("gone")
    named = list(dict.fromkeys(named))
    if len(named) > PLUGIN_DIRS:
        why.add("many")
    roots: list[Path] = []
    for folder in named[:PLUGIN_DIRS]:
        if os.path.isdir(folder):
            inside, more = _with_manifests(folder)
            roots += [folder, *inside]
            why |= {"big"} if more else set()
        elif os.path.exists(folder):
            why.add("archive")
    home = store.claude_home()
    inside, more = _with_manifests(home / "skills")
    roots += inside
    why |= {"skills"} if more else set()
    buckets, more = _with_manifests(home / "plugins" / "synced", any_folder=True)
    why |= {"synced"} if more else set()
    for bucket in buckets:
        inside, more = _with_manifests(bucket)
        roots += inside
        why |= {"synced"} if more else set()
    folders = [folder for folder in named[:PLUGIN_DIRS] if os.path.isdir(folder)] + [home / "plugins" / "synced", *buckets]
    return _names(roots), why, folders


def _names(roots: list[Path]) -> list[tuple[Path, list[str]]]:
    """Each plugin folder with the name Claude Code gives it: its manifest's, else its folder's."""
    def name(root: Path) -> str:
        given = agents.manifest(root).get("name")
        return given if isinstance(given, str) and given else root.name
    return [(root, [name(root)]) for root in dict.fromkeys(roots)]


def _project_plugins(project: Path) -> tuple[list[tuple[Path, list[str]]], bool]:
    """The plugins in the project's skills folder, which load as `<name>@skills-dir` once the session is trusted, and
    whether that folder holds more folders than are looked at. Unmeasured, since `-p` loads none: a trusted session
    needs the interactive dialog."""
    started = os.environ.get("CLAUDE_PROJECT_DIR")

    def find() -> tuple[list[tuple[Path, list[str]]], bool]:
        roots, more = [], False
        for base in dict.fromkeys(os.path.join(folder, ".claude", "skills") for folder in (started or project, project)):
            inside, cut = _with_manifests(base)
            roots, more = roots + inside, more or cut
        return _names(roots), more
    return cfg._kept(("project plugins", project, started), find)


def _over_input() -> tuple[bool, bool]:
    """Whether plugins, and folders, can reach this session over its input: a stream-json input takes `reload_plugins`
    and `initialize` requests that add plugins, and an `initialize` request's `additionalDirectories` where
    `--initialize-fields` names it (measured on 2.1.351). Where the arguments can't be read for sure, any mention counts."""
    argv, parsed, sure = _launch()
    formats = [launch.last(parsed, "--input-format")] if sure else launch.mentions(argv, "--input-format")
    fields = [value for option, value in parsed if option == "--initialize-fields"] if sure else \
        launch.mentions(argv, "--initialize-fields")
    streams = "stream-json" in formats
    return streams, streams and any("additionalDirectories" in (value or "") for value in fields)


def _fits(path: Path | str, most: int) -> bool:
    """Whether Claude Code loads the file for its size; one whose size can't be read counts as loaded."""
    try:
        return os.stat(path).st_size <= most
    except (OSError, ValueError):
        return True


def _loads(path: Path, most: int, source: str, search: _Search) -> bool:
    """`_fits`, keeping each file it drops in the search, since one that grew past the size may still run as it was. A
    synced skill's size limit isn't measured, so none is dropped."""
    if source == "synced" or _fits(path, most):
        return True
    search.dropped.append(path)
    return False


def _newest(path: Path | str) -> float | None:
    """The latest time `path`, or what a link at it leads to, can have been last made, moved or changed, or None where
    that can't be read. Off Windows nothing sets the status change time back, so a rename, a link swapped in or a reset
    time can't hide a change."""
    try:
        own = os.lstat(path)
        # A plain entry gives stat the same answer; a link or a Windows junction leads on.
        stats = (own, os.stat(path)) if stat.S_ISLNK(own.st_mode) or getattr(own, "st_reparse_tag", 0) else (own,)
    except (OSError, ValueError):
        return None
    return max(map(launch.changed_by, stats))


def _since(paths: Iterable[Path], began: float, absent: bool = True) -> bool:
    """Whether any of `paths` changed at or after `began`; one that can't be read counts only with `absent`."""
    return any(absent if (when := _newest(path)) is None else when >= began for path in paths)


def _chain(path: Path, top: Path) -> list[Path]:
    """`path` and each folder above it up to `top`: a rename or a link anywhere on the way changes what a name leads to."""
    steps = [path]
    for folder in path.parents:
        steps.append(folder)
        if folder == top:
            return steps
    return [path]


def _top(path: Path, search: _Search) -> Path:
    """Where the folders Claude Code read a skill file through begin: the folder above its plugin, or above a synced
    plugin's account folder, else its `.claude`."""
    return _top_of(path, search.homes.get(path))


def _top_of(path: Path, root: Path | None, home: Path | None = None) -> Path:
    home = home or store.claude_home()
    if root is not None:
        synced = home / "plugins" / "synced"
        return synced if root.parent.parent == synced else root.parent
    return home if home in path.parents else next((p for p in path.parents if p.name.lower() == ".claude"), path.parent)


def _held() -> dict:
    """Which folder each top folder on the way to a skill was when this process's first session start recorded it, by
    path."""
    held = agents.recorded_skills().get("held")
    return held if isinstance(held, dict) else {}


def _since_read(folder: Path, began: float) -> float:
    """From when a change in `folder` counts: Claude Code's start, which reads it, or in a worktree this process made,
    when the record was kept, after the worktree was made."""
    return agents.read_at(folder, began)


def _moved(path: Path | str, since: float) -> bool:
    return (when := _newest(path)) is not None and when >= since


def _written(folder: Path, home: Path | None = None) -> bool:
    """Whether Claude Code writes in `folder` as it starts or syncs, so its own time can't tell a change: the config
    folder, the synced folders and their account folders, and the folders around a worktree this process made."""
    text, base = str(folder), str(home or store.claude_home())
    if text in agents.made_around():
        return True
    if not text.startswith(base):
        return False
    synced = _synced_folders(base)
    return text == base or text in synced or os.path.dirname(text) in synced


@functools.lru_cache(maxsize=8)
def _synced_folders(home: str) -> tuple[str, str]:
    return str(Path(home, "skills", "synced")), str(Path(home, "plugins", "synced"))


def _renamed_in(step: Path, since: float) -> bool:
    """Whether a recorded skills or commands folder shows a rename in it that Windows hides from the entry itself."""
    return WRITE_TIMES and step.name.lower() in ("skills", "commands") and _moved(step, since)


def _changed(path: Path, top: Path, began: float) -> Path | None:
    """The change nearest the skill file on the way to it from `top`: the file, or the first folder above it, that
    changed since Claude Code read it, else None. A folder the session start recorded counts only once it is another
    folder, or was missing then, and on Windows a skills or commands folder also by its own write time; above one that
    is the folder it was, nothing counts."""
    held, since, home = _held(), _since_read(path.parent, began), store.claude_home()
    for step in _chain(path, top):
        if str(step) in held:
            if not agents.same_folder(step, held[str(step)]) or _renamed_in(step, since):
                return step
            break  # the folder it was, so nothing above it changes what is below
        # Each sync round rewrites files in its account's folder; one swapped in still changes the folder above.
        elif step.parent not in (home / "skills" / "synced", home / "plugins" / "synced") and (
                (when := _newest(step)) is None or when >= since):
            return step
    return None


def _stirred(folder: Path, kind: str, wanted: Iterable[str], top: Path, began: float) -> tuple[Path | None, set[str]]:
    """The first of `folder`, the folders on the way to it from `top`, and what in it can change which file a name
    reaches, that isn't as Claude Code read it, else None; and the paths in it that were timed. A skills folder counts
    with each skill folder and its SKILL.md; a commands folder whose files go by path, with the file and folder of each
    name in `wanted`; a "colon" one, with the entry of each name in `wanted` and its SKILL.md; a plugin's commands
    folder, with every folder and .md file in it. A folder missing at the start loaded nothing."""
    wanted = frozenset(wanted) if kind in ("commands", "colon") else frozenset()
    return cfg._kept(("stirred", folder, kind, wanted, top, began), lambda: _stir(folder, kind, wanted, top, began))


def _stir(folder: Path, kind: str, wanted: frozenset[str], top: Path, began: float) -> tuple[Path | None, set[str]]:
    held, timed = _held(), set()
    if held.get(str(folder), ()) is None:
        return None, timed
    home, since = store.claude_home(), _since_read(folder, began)
    for step in _chain(folder, top):
        was = held.get(str(step), ())
        if was is None:
            return None, timed  # missing at the start, so nothing in it was loaded
        if was != () and not agents.same_folder(step, was):
            return step, timed
        if was != () and step != folder and not _renamed_in(step, since):
            break  # the folder it was, so nothing above it changes what is below
        if not _written(step, home) and _moved(step, since):
            return step, timed
    if not os.path.lexists(folder):
        if str(folder) not in held and _below_start(folder):
            return None, timed  # Claude Code loads a nested folder only after work there, which `loaded_nested` checks
        # Gone since, or never there: the nearest folder above that is there tells which.
        up = next((p for p in folder.parents if os.path.lexists(p)), None)
        if up is None or held.get(str(up), ()) is None:
            return None, timed
        if up == home and folder.parent == home:
            # Not recorded as missing, so the config folder's own time decides, though Claude Code may write there.
            return (up if _moved(up, since) else None), timed
        return (up if not _written(up, home) and _moved(up, _since_read(up, began)) else None), timed
    # Paths stay strings here, since a large folder has thousands of entries.
    if kind == "colon":
        paths = [str(folder / name / entry) for name in wanted for entry in ("", "SKILL.md")]
    elif kind == "commands":
        paths = [str(folder / entry) for name in wanted for entry in (f"{name}.md", name)] + [str(folder / "SKILL.md")]
    else:
        paths, written, personal = [], _written(folder, home), folder == home / "skills"
        try:
            with os.scandir(folder) as listing:
                for entry in itertools.islice(listing, SCAN_ENTRIES):
                    if entry.name.startswith(".") and written:
                        continue  # a sync round's own files
                    if personal and entry.name == "synced":
                        continue  # the synced skills have their own record
                    if _isdir(entry):
                        paths += [entry.path, os.path.join(entry.path, "SKILL.md")] if kind == "skills" else [entry.path]
                    elif kind == "plugin" and entry.name.lower().endswith(".md"):
                        paths.append(entry.path)
        except (OSError, ValueError):
            pass
        if written:  # an account folder of synced skills: each skill folder it held is recorded
            paths += [key for key in held if Path(key).parent == folder]
    for path in paths:
        timed.add(path)
        was = held.get(path, ())
        if was is not None and was != () and not agents.same_folder(path, was) or _moved(path, since):
            return Path(path), timed
    return None, timed


def _below_start(folder: Path) -> bool:
    """Whether `folder` is a `.claude/skills` or `.claude/commands` folder of a folder below the start folder."""
    session = os.environ.get("CLAUDE_PROJECT_DIR")
    return bool(session) and folder.parent.name.lower() == ".claude" and Path(session) in folder.parent.parent.parents


def _left(search: _Search, began: float, name: str) -> Path | None:
    """The first folder the search listed, or what in it can change which file a name reaches, that isn't as Claude
    Code read it, else None: a skill deleted, renamed or renamed by `name` there may still run. Where a plugin Claude
    Code surely loaded has the colon name, a folder listed for a skill of that name counts only by a skill folder of
    exactly the name."""
    timed: set[str] = set()
    skip, home = search.broad if search.answered else set(), store.claude_home()
    for folder in dict.fromkeys(search.looked):
        top = _top_of(folder, search.within.get(folder), home)
        if folder in skip:
            step = _colon_gone(folder, name, top, began)
        else:
            step, seen = _stirred(folder, search.kinds.get(folder, "plugin"), search.wanted.get(folder, ()), top, began)
            timed |= seen
        if step is not None:
            return step
    reads: dict[Path, float] = {}
    for path in dict.fromkeys([*search.read, *search.dropped]):
        if str(path) in timed or path.parent in skip or path.parent.parent in skip:
            continue
        if path.parent not in reads:
            reads[path.parent] = _since_read(path.parent, began)
        if _moved(path, reads[path.parent]):
            return path
    return None


def _colon_gone(folder: Path, name: str, top: Path, began: float) -> Path | None:
    """Where a skill folder of exactly the colon name, which Claude Code runs over the plugin's own skill of that name
    (measured on 2.1.351 and 2.1.352), may not hold what Claude Code read: one the session start recorded there that is
    another folder now, or one there now, by its time and its SKILL.md's; with no record, also by `folder` and the
    folders on the way."""
    kept = agents.recorded_skills().get("colon")
    entries = kept.get(str(folder)) if isinstance(kept, dict) else None
    if not isinstance(entries, dict):
        return _stirred(folder, "colon", [name], top, began)[0]
    path, was = folder / name, entries.get(name)
    if was is None and not os.path.lexists(path):
        return None
    since = _since_read(folder, began)
    # A file number can come back for a folder made anew, so its time counts as well.
    if was is not None and not agents.same_folder(path, was) or _moved(path, since) or _moved(path / "SKILL.md", since):
        return path
    return None


def _beside_own(name: str, skill: str, it: str, files: list[Path], search: _Search, project: Path) -> str:
    """`_unseen` for one of this plugin's own names: this plugin is loaded, so only another skill of the name, or a copy
    of one that changed since the start, can run in place of its own, whose files the check leaves alone."""
    def ours(path: Path) -> bool:
        return path == cfg.PLUGIN_ROOT or cfg.PLUGIN_ROOT in path.parents
    others = copy.copy(search)
    others.looked = [folder for folder in search.looked if not ours(folder)]
    others.read = [path for path in search.read if not ours(path)]
    others.dropped = [path for path in search.dropped if not ours(path)]
    return _unseen(name, skill, it, [path for path in files if not ours(path)], others, project, set(), False, False)


def _synced(search: _Search) -> list[Path]:
    """The folders, one per account, that Claude Code syncs claude.ai skills into; a session loads its own account's."""
    return [Path(entry.path) for entry in _subdirs(store.claude_home() / "skills" / "synced", search)]


def _unheld(name: str, skill: str, it: str, files: list[Path], search: _Search, project: Path) -> str:
    """Why the skill may run from a plugin or a copy the router can't read, which only the mod can hold to the limits: the
    refusal, or "" where none applies. A bare name reaches a plugin's skill or command by its `name`, unless a skill or
    command Claude Code read at the start has exactly that name, a command only where no nested skill has it."""
    settled = _settled(name, project, not search.below)
    reach = _plugin_style(name) or ":" not in name and not settled
    why = _unrecorded(project)[1] | ({"skills"} if _project_plugins(project)[1] else set()) if reach else set()
    unread = next((reason for reason in UNREAD_PLUGINS if reason in why), None)
    if unread:
        what, fix = UNREAD_PLUGINS[unread]
        return (f"the search for {skill} couldn't read every plugin this session loads ({what}), so the router can't tell "
                f"whether a skill of that name in a plugin it can't read forks a subagent onto a model outside the max_tier "
                f"or min_tier the user set, {MOD}, so {it} can't run. Ask the user to {fix}, or to change max_tier or "
                "min_tier in /config.")
    return _unseen(name, skill, it, files, search, project, why, reach, settled)


def _shown(path: Path, project: Path) -> str:
    """`path` for a refusal, from the project folder where it is under it, else in full; a stand-in where it isn't plain."""
    return cfg.plain_path(path.relative_to(project) if project in path.parents else path) or "a skill file or folder"


def _unseen(name: str, skill: str, it: str, files: list[Path], search: _Search, project: Path, why: set[str],
            reach: bool, settled: bool) -> str:
    """Why the skill may run from a copy the router can't read, which only the mod can hold to the limits: the refusal,
    or "" when none applies."""
    began = launch.started(os.environ.get("CLAUDE_PID"))  # None where it can't be read
    # A file dropped for its size may have grown past it since Claude Code read it.
    changed = None if began is None else next((step for path in dict.fromkeys([*files, *search.dropped])
                                               if (step := _changed(path, _top(path, search), began))), None)
    if changed is not None and _held().get(str(changed), ()) is None:
        return (f"{_shown(changed, project)} was made after this session started, so Claude Code may not have read {skill} "
                f"there and may run another skill of that name, which the router can't read, {MOD}, so {it} can't run. "
                f"{RESTART}")
    if changed is not None:
        return (f"{_shown(changed, project)} changed after this session started, and Claude Code may still run the copy of "
                f"{skill} it read before, which the router can't read, {MOD}, so {it} can't run. {RESTART}")
    if search.untold == "open":
        return (f"this message also reads or writes a file, which can load a nested skill called {skill} that Claude Code "
                f"notes in the transcript only after the message, so the router can't tell which copy runs, {MOD}, so "
                f"{it} can't run. Call it again in a message of its own, or ask the user to change max_tier or min_tier in "
                "/config.")
    if search.untold == "outside":
        return (f"a /cd moved this session out of the folder it started in, and Claude Code may run {skill} from a skill "
                f"it loaded there, which the router doesn't read, {MOD}, so {it} can't run. {RESTART}")
    if search.untold == "over":
        return (f"Claude Code loaded nested skills from more than {LOADS_KEPT} folders in this session, more than the "
                f"router keeps track of, so it can't tell whether one it loaded is {skill} and has changed since, {MOD}, "
                f"so {it} can't run. {RESTART}")
    if search.untold == "start":
        return (f"the start time of this Claude Code process can't be read, so the router can't tell which skills it "
                f"loaded since, and whether it runs {skill} from a copy that has changed or gone since, {MOD}, so {it} "
                "can't run. Ask the user to change max_tier or min_tier in /config.")
    if search.untold:
        return (f"this session's transcript, which says which nested skills Claude Code loaded, can't be read, as with "
                f"--no-session-persistence, so the router can't tell whether Claude Code runs {skill} from a copy it "
                f"loaded that has changed or gone since, {MOD}, so {it} can't run. Ask the user to run it in a session "
                "that keeps its transcript, or to change max_tier or min_tier in /config.")
    if search.gone:
        return (f"Claude Code loaded skills from {_shown(search.gone[0], project)} in this session, and that folder has "
                f"changed since, so it may still run a copy it loaded there as {skill}, which the router can't read, "
                f"{MOD}, so {it} can't run. {RESTART}")
    if "unsure" in why:
        return (f"this session's launch arguments can't be read for sure, as in a `--bg` session, so the router can't "
                f"tell which plugins they load or whether one replaces {skill}, {MOD}, so {it} can't run. Ask the user to "
                "run it in a session started without --bg, or with no max_tier or min_tier set in /config.")
    left = None if settled or began is None else _left(search, began, name)
    if left is not None:
        return (f"{_shown(left, project)} changed after this session started, and Claude Code may still run a copy of "
                f"{skill} it read before, from a skill since deleted, renamed or given another name there, which the "
                f"router can't read, {MOD}, so {it} can't run. {RESTART}")
    if ":" not in name and _over_input()[1] and not _settled(name, project, False):
        return (f"this session can add folders over its input (--initialize-fields names additionalDirectories), which "
                f"the router can't read, and no project or personal skill folder named {it} that Claude Code read at the "
                f"start holds the name, {MOD}, so {it} can't run. Ask the user to {LET_MOD}, or to change max_tier or "
                "min_tier in /config.")
    if "stdin" in why:
        return (f"this session reads its input as stream-json, as the Agent SDK and the IDE extensions do, and a plugin "
                f"sent over that input may hold {skill}, which the router can't read, {MOD}, so {it} can't run. Ask the "
                f"user to {LET_MOD}, or to change max_tier or min_tier in /config.")
    if "gone" in why:
        return (f"a folder this session loaded plugins from at its start, by --plugin-dir or CLAUDE_CODE_PLUGIN_DIRS, is "
                f"gone, so the router can't read the plugin "
                f"Claude Code loaded from it, which may hold {skill}, {MOD}, so {it} can't run. {RESTART}")
    if reach and began is not None and _plugins_moved(name, search, project, began):
        return (f"a plugin folder {skill} may come from changed after this session started, and Claude Code runs what it "
                f"held then until the plugins reload, which the router can't read, {MOD}, so {it} can't run. {RESTART}")
    return ""


def _plugins_moved(name: str, search: _Search, project: Path, began: float) -> bool:
    """Whether a plugin the name may reach changed since the start where it wasn't found, or a plugin that a folder the
    session loads plugins from held then is gone or another folder: Claude Code may run either."""
    roots = [root for root, _, _ in _plugin_matches(name, True, project)] if _plugin_style(name) else \
        [root for root, _ in _every_plugin(True, project)]
    found = set(search.homes.values())
    folders = [folder for root in roots if root not in found for folder in (root, root / "skills", root / "commands")]
    if _since(folders, began, absent=False):
        return True
    record = agents.recorded_skills()
    groups, names = (value if isinstance(value, dict) else {} for value in (record.get("groups"), record.get("names")))
    if any(isinstance(members, dict) and not all(agents.same_folder(root, was) for root, was in members.items())
           for members in groups.values()):
        return True
    # A sync round rewrites an account folder's own files, so one with no record counts only through the folder above.
    synced = store.claude_home() / "plugins" / "synced"
    # Claude Code keeps the name a plugin's manifest gave it at the start until the plugins reload.
    for root, (own,) in _unrecorded(project)[0]:
        kept = names.get(str(root))
        if own != kept if kept is not None else synced not in root.parents and _moved(
                root / ".claude-plugin" / "plugin.json", _since_read(root, began)):
            return True
    rest = [folder for folder in _session_folders(project) if str(folder) not in groups and folder.parent != synced]
    return _since(rest, began, absent=False)


def start_folders(project: Path, made: Iterable[str] = ()) -> dict:
    """What the session start keeps for the skill lookup: which folder each top folder on the way to a skill, and each
    synced skill, is (`held`), which plugins each folder the session loads plugins from holds (`groups`), the name each
    plugin with no install record goes by (`names`), the entries of each skills folder whose names hold a colon
    (`colon`), and how `enabledPlugins` sets each plugin id (`switch`). A folder changed since Claude Code read it at its
    start may not be the one it read, and one with no file number can't be told by it, so both are left to the time
    check, and a settings file changed since then leaves no switch kept. A worktree in `made`, which this process made
    under a second ago, is kept as it is."""
    home = store.claude_home()
    began = launch.started(os.environ.get("CLAUDE_PID"))
    trees = [Path(tree) for tree in made]
    around = agents.around(trees)
    managed = [Path(settings.MANAGED_SETTINGS[0]).parent / ".claude"] if settings.MANAGED_SETTINGS else []
    roots = cfg.skill_folders(project)
    mains = [main for folder in roots if (main := cfg.main_checkout(folder))]
    bases = [folder / ".claude" for folder in (*roots, *mains, *added_folders(project), *listed_folders(project))]
    tops = [step for base in (*bases, *managed, home) for step in (base, base / "skills", base / "commands")]
    synced, plugins = home / "skills" / "synced", home / "plugins" / "synced"
    accounts = _with_manifests(synced, any_folder=True)[0]
    tops += [synced, *accounts, *(skill for account in accounts for skill in _with_manifests(account, any_folder=True)[0]),
             plugins]
    tops += [root for root, _ in _every_plugin(True, project)]

    def fresh(folder: Path) -> bool:
        return str(folder) in around or any(folder == tree or tree in folder.parents for tree in trees)

    def kept(folder: Path) -> bool:
        # Claude Code writes in the config folder and the synced ones as it starts or syncs, so their times can't tell.
        if began is None or fresh(folder) or _written(folder, home) or \
                os.path.dirname(os.path.dirname(str(folder))) == str(synced):
            return True
        if os.path.lexists(folder):
            return not _moved(folder, began)
        # Missing then where the folder above is unchanged, or is one Claude Code writes in as it starts: the config
        # folder, or a worktree this process made, the folder holding it or the .claude folder above that.
        up = next((p for p in folder.parents if os.path.lexists(p)), None)
        return up is not None and (fresh(up) or _written(up, home) or not _moved(up, began))

    def known(folder: Path) -> tuple | None | bool:
        identity = agents._identity(folder)
        return identity if kept(folder) and not isinstance(identity, str) else False
    groups = {}
    for folder in _session_folders(project):
        inside = _with_manifests(folder, any_folder=folder == plugins)[0]
        members = {str(member): known(member) for member in (inside if plugins in (folder, folder.parent) else [folder, *inside])}
        if known(folder) is not False and False not in members.values():
            groups[str(folder)] = members
    names = {str(root): own for root, (own,) in _unrecorded(project)[0]
             if plugins in root.parents or kept(root / ".claude-plugin" / "plugin.json")}
    held = {str(step): identity for step in dict.fromkeys(tops) if (identity := known(step)) is not False}
    colon = {str(folder): entries for folder in dict.fromkeys(base / "skills" for base in (*bases, *managed, home))
             if isinstance(held.get(str(folder)), tuple) and (entries := _colon_entries(folder)) is not None}
    # Claude Code writes in the config folder and around a worktree it made as it starts, with no settings file changed.
    switch = _switches(project, began, frozenset({str(home), *around}), tuple(trees))
    return {"held": held, "groups": groups, "names": names, "colon": colon, "switch": switch}


def _colon_entries(folder: Path) -> dict | None:
    """The entries of a skills folder whose names hold a colon, by what each is; None where it can't be listed whole."""
    found: dict[str, tuple] = {}
    try:
        with os.scandir(folder) as listing:
            for count, entry in enumerate(listing):
                if count >= SCAN_ENTRIES:
                    return None
                if ":" in entry.name:
                    identity = agents._identity(entry.path)
                    if not isinstance(identity, tuple):
                        return None
                    found[entry.name] = identity
    except (OSError, ValueError):
        return None
    return found


def _with_manifests(folder: Path | str, any_folder: bool = False) -> tuple[list[Path], bool]:
    """The folders in `folder` that hold a plugin manifest (with `any_folder`, those not starting with "."), and whether
    it has more folders than are looked at."""
    found: list[Path] = []
    folders = 0
    try:
        with os.scandir(folder) as listing:
            for entry in listing:
                if not _isdir(entry):
                    continue
                folders += 1
                if folders > SCAN_ENTRIES:
                    return sorted(found), True
                if not entry.name.startswith(".") if any_folder else \
                        os.path.isfile(os.path.join(entry.path, ".claude-plugin", "plugin.json")):
                    found.append(Path(entry.path))
    except (OSError, ValueError):
        pass
    return sorted(found), False


def _manifests(root: Path, search: _Search) -> list[dict]:
    """What declares the plugin's skills and commands. With no limit a plugin's skill is never refused, so its marketplace
    entries aren't read."""
    return cfg._kept(("manifests", root, search.unsure), lambda: agents.manifests(root) if search.unsure else
                     [agents.manifest(root)])


def _in_plugin(root: Path, leaf: str, search: _Search, whole: str | None = None) -> list[Found]:
    """The skills of a plugin: its skills/ folder, the folders its manifest or marketplace entry names in `skills`, and a
    SKILL.md at its root when it has neither, which goes by the plugin's name too."""
    sources = _manifests(root, search)
    named = [item for source in sources for item in agents.named_paths(source.get("skills"))]
    own = [root.parent.name, root.name, *(source["name"] for source in sources if isinstance(source.get("name"), str))]
    found = _in_skills(root / "skills", leaf, "plugin", search, whole)
    # A folder the manifest and the marketplace entry both list, or the skills folder, is read once.
    default, seen = os.path.normpath(root / "skills"), set()
    for item in named:
        key = os.path.normpath(root / item)
        if key not in seen and agents._inside(root / item, root):  # Claude Code loads no listed path that leaves the plugin
            seen.add(key)
            # One in skills/ itself was read above.
            found += ([] if (root / item).parent == root / "skills" else
                      _in_folder(root / item, leaf, "plugin", search, whole, own if root / item == root else ())) \
                + ([] if key == default else _in_skills(root / item, leaf, "plugin", search, whole))
    if not named and not (root / "skills").is_dir():
        found += _in_folder(root, leaf, "plugin", search, whole, own)
    return found


def _every_plugin(limited: bool, project: Path) -> list[tuple[Path, str]]:
    """Each plugin's folder, with where it comes from: this one, the installed ones, the project's skills folder's, and
    under a limit those with no install record."""
    found = [(cfg.PLUGIN_ROOT, "plugin"), *((root, "plugin") for root in agents.installed_roots())]
    found += [(root, "project") for root, _ in _project_plugins(project)[0]]
    found += [(root, "plugin") for root, _ in _unrecorded(project)[0]] if limited else []
    first: dict[Path, str] = {}
    for root, source in found:
        first.setdefault(root, source)
    return list(first.items())


def _plugin_named(root: Path, called: str, search: _Search, commands: bool = True) -> list[Found]:
    """A plugin's skills and commands that a bare name reaches: only by their `name` (measured on 2.1.351 and 2.1.352),
    never by their folder or file. Without `commands`, only its skills."""
    return [(path, source) for path, source in _in_plugin(root, called, search) if _is_named(path, called, search)] \
        + (_named_commands(root, called, search) if commands else [])


def _named_commands(root: Path, called: str, search: _Search, colon: bool = False) -> list[Found]:
    """A plugin's command files whose `name` is `called`, in commands/ or below; with `colon`, `called` follows the plugin's
    name and a file below goes by `plugin:sub:name` (2.1.351 and 2.1.352). A file the manifest maps runs with the map's
    text and model (2.1.351 and 2.1.352)."""
    *below, leaf = called.split(":") if colon else [called]
    declared, mapped = [], []
    for source in _manifests(root, search):
        value = source.get("commands")
        declared += [root / item for item in agents.named_paths(value) if agents._inside(root / item, root)]
        for entry in value.values() if isinstance(value, dict) else ():
            file = entry.get("source") if isinstance(entry, dict) else None
            if isinstance(file, str) and agents._inside(root / file, root) and os.path.isfile(root / file):
                mapped.append((root / file, entry))
    found: list[Found] = []
    for folder in dict.fromkeys([root / "commands", *declared]):
        if folder in declared and os.path.isfile(folder):
            files = [folder]
        else:
            files = _markdown(folder, search) if not colon else \
                _markdown(folder.joinpath(*below), search, deep=False) if below and all(map(_safe, below)) else []
            files += _markdown(folder, search, deep=False) if colon else []
        for path in dict.fromkeys(files):
            want = leaf if colon and path.parent != folder else called
            if _is_named(path, want, search) and _loads(path, FILE_BYTES, "plugin", search):
                found.append((path, "plugin"))
    for path, entry in mapped:
        if _is_named(path, called, search) and _loads(path, FILE_BYTES, "plugin", search):
            text, model = entry.get("content"), entry.get("model")
            found.append((path, "plugin"))
            search.forms.setdefault(path, []).append((text.encode("utf-8", "replace") if isinstance(text, str) else None,
                                                      model if isinstance(model, str) else None))
    return found


def _markdown(folder: Path | str, search: _Search, deep: bool = True) -> list[Path]:
    """The .md files in a folder and, when `deep`, the folders below it, as far as the search may look."""
    found: list[Path] = []
    try:
        for top, dirs, files in os.walk(folder):
            if not search.spend("dirs"):
                break
            search.listed(Path(top), "plugin")
            dirs[:] = sorted(dirs) if deep else []
            found += [Path(top, name) for name in sorted(files) if name.lower().endswith(".md")]
    except ValueError:  # a NUL in the path
        pass
    return found


def _is_named(path: Path, called: str, search: _Search) -> bool:
    if not search.spend("files"):
        return False
    info = _read(path, search)
    if not info["name_sure"]:
        if search.unsure:
            search.guessed.add(path)
        return search.unsure
    return _same(info["name"], called)


def _plugin_commands(root: Path, prefix: list[str], leaf: str, search: _Search) -> list[Found]:
    """The commands of a plugin: its commands/ folder, and the files, folders and map of names that its manifest or
    marketplace entry gives in `commands`."""
    found, called = _commands(root / "commands", prefix, leaf, "plugin", search), ":".join([*prefix, leaf])
    for declared in (source.get("commands") for source in _manifests(root, search)):
        for item in agents.named_paths(declared):
            if agents._inside(root / item, root):
                single = os.path.isfile(root / item)
                found += _commands(root / item, prefix, leaf, "plugin", search) if not single else \
                    [(root / item, "plugin")] if _same((root / item).stem, called) else []
        for name, entry in declared.items() if isinstance(declared, dict) else ():
            if not isinstance(entry, dict) or not _same(name, called):
                continue
            file, text, model = entry.get("source"), entry.get("content"), entry.get("model")
            path = root / (file if isinstance(file, str) else ".claude-plugin/plugin.json")
            if isinstance(text, str) or isinstance(file, str) and agents._inside(path, root):
                found.append((path, "plugin"))
                search.forms.setdefault(path, []).append((text.encode("utf-8", "replace") if isinstance(text, str) else None,
                                                          model if isinstance(model, str) else None))
    return found


def _files(name: str, project: Path, unsure: bool = False, until: float | None = None, limited: bool = False,
           held: bool = False, loads: Loads | bool = False) -> tuple[list[Found], bool, _Search]:
    """Every file a skill or command called `name` may be, wherever Claude Code loads one from, by folder name or the
    name its frontmatter gives (or, with `unsure`, a `name` this reader can't tell); whether the search stopped short of
    looking everywhere; and the search, with the files found only for a `name` it can't tell. A bare name walks the
    nested skills folders, the slow part in a large repository, unless a project, added or personal folder Claude Code
    loaded at start has a skill folder or a command file of exactly that name, which Claude Code runs over a nested one;
    a nested twin can take the name from a skill that only its `name` gives. A colon name walks them only where a
    nested skill's `name` can hold it (`NO_NESTED`). `limited` adds the folders the session's first start looked in, and
    `held` says the mod holds every subagent to the limits. `loads` is `loaded_nested`, where the skills Claude Code
    loaded after its start are checked; with none given, they aren't."""
    search, found = _Search(unsure, until), []
    *prefix, leaf = name.split(":")
    folders = _outside(cfg.project_folders(project), project)
    roots = _outside(list(dict.fromkeys([*cfg.skill_folders(project), *(agents.recorded(project, roots=True) if limited
                                                                        else ())])), project)
    (added, sure), listed = _added(project), _beside(project, limited)
    search.cut, added = len(added) > ADD_DIRS, added[:ADD_DIRS]
    managed = [Path(settings.MANAGED_SETTINGS[0]).parent] if settings.MANAGED_SETTINGS else []
    bases = [(f / ".claude", "project") for f in roots] + [(f / ".claude", "user") for f in (*added, *managed)] \
        + [(store.claude_home(), "user")]
    # A linked worktree with no skills or commands folder of its own loads its main checkout's. Under a limit, so does
    # one the session started in with none, whatever its .git file or folders are now.
    through = [(main / ".claude", os.path.isdir(f / ".claude" / "skills"), os.path.isdir(f / ".claude" / "commands"))
               for f in roots if (main := cfg.main_checkout(f))]
    if limited:
        was = [(main / ".claude", had_skills, had_commands) for main, _, had_skills, had_commands in agents.recorded_through()]
        through += was
    skill_bases = bases + list(dict.fromkeys((main, "project") for main, own_skills, _ in through if not own_skills))
    command_bases = bases + list(dict.fromkeys((main, "project") for main, _, own_commands in through if not own_commands))
    below = [segment for part in prefix for segment in part.split("/")]
    # Where the start was recorded, only a worktree with no folder of the kind then had its main checkout's loaded.
    began = limited and was or through
    skill_mains, command_mains = {main for main, had, _ in began if not had}, {main for main, _, had in began if not had}

    # A folder only maybe added is searched, but can't outrank a nested skill, and no probe has loaded a managed skill.
    loaded = {f / ".claude" for f in cfg.launch_folders()} | {base for base, source in bases if source == "user" and (
        sure or base.parent not in added) and base.parent not in managed}

    def outranks(folder: Path, entry: str, path: Path, hits: list[Found], mains: set[Path]) -> tuple[bool, bool]:
        """Whether a hit is the one that runs over a nested skill of the name, and over a listed folder's."""
        # A skill folder of exactly the name, in a folder Claude Code loaded at start, runs over a nested skill
        # (skills.md, "Load skills in monorepos"), and a skill that only gives the name in its `name` doesn't. Any other
        # folder, one a `/cd` moved to included, and another case are left to the walk.
        base = folder.parent
        if base not in loaded and base not in mains or not any(found == path for found, _ in hits):
            return False, False
        try:
            exact = entry in os.listdir(folder)
        except OSError:
            return False, False
        return exact and base in loaded, exact and base.parent not in added

    # Every folder but the nested ones is read first, so only nested ones can be left unread when the search stops.
    shadowed, own, kept = False, False, False
    if not prefix:
        lent, read = range(len(roots), len(roots) + len(added)), []  # where the added folders sit in skill_bases
        for i, (base, source) in enumerate(skill_bases):
            hits = _in_skills(base / "skills", leaf, source, search)
            wins = outranks(base / "skills", leaf, base / "skills" / leaf / "SKILL.md", hits, skill_mains)
            shadowed = shadowed or wins[0]
            holds = bool(wins[1]) and (not (added or listed or limited) or
                                       _named_at_start(base / "skills" / leaf / "SKILL.md", base, SKILL_BYTES))
            own, kept = own or holds and bool(added or listed), kept or holds
            read.append((i in lent, hits))
        # Measured on 2.1.351: an added folder's skill is `folder:skill` where a project or personal skill folder
        # has the name, while a project's command leaves it the plain name.
        found += [hit for added_here, hits in read if not (added_here and own) for hit in hits]
        for base, source in command_bases:
            hits = _in_commands(base / "commands", [], leaf, source, search)
            wins = outranks(base / "commands", f"{leaf}.md", base / "commands" / f"{leaf}.md", hits, command_mains)
            # Measured on 2.1.351 and 2.1.352: a command of the start folder's chain, an --add-dir folder or your own runs
            # over a nested skill of the name.
            shadowed = shadowed or wins[0]
            holds = bool(wins[1]) and (not (listed or limited) or
                                       _named_at_start(base / "commands" / f"{leaf}.md", base, FILE_BYTES))
            own, kept = own or holds and bool(listed), kept or holds and source == "project"
            found += hits
        # Measured on 2.1.350 and 2.1.351: a project's or the user's own skill or command of exactly the name runs over a listed folder's.
        search.cut = search.cut or not own and len(listed) > LISTED_DIRS
        for folder in listed[:LISTED_DIRS] if not own else ():
            found += _in_skills(folder / ".claude" / "skills", leaf, "user", search) \
                + _in_commands(folder / ".claude" / "commands", [], leaf, "user", search)
        # Measured on 2.1.351 and 2.1.352: a project or personal skill folder, or a project command file, of exactly the
        # name runs over a plugin's skill or command that gives it in its `name`.
        for root, source in _every_plugin(limited, project) if not kept else ():
            marks = _marks(search)
            hits = [(path, source) for path, _ in _plugin_named(root, leaf, search, limited or source == "project")]
            _inside_plugin(search, root, hits, marks)
            found += hits
        for bucket in _synced(search) if limited and not kept else ():
            found += _in_skills(bucket, leaf, "synced", search)
        if shadowed:  # no nested skill runs over it, so the walk can't change what runs
            return found, search.cut, search
        for skills in _nested(folders, search, added):
            hits = _in_skills(skills, leaf, "project", search)
            search.below, found = search.below or bool(hits), found + hits
        if loads is not False:
            _recorded(loads, [], leaf, search, found, project)
            # Measured on 2.1.351 and 2.1.352: a bundled skill runs over a nested one of its name.
            if not (leaf in BUNDLED and (loads.offered is None or leaf in loads.offered)):
                _rows(name, leaf, [], loads, search, project)
        search.below = search.below or bool(search.gone)
        return found, search.cut, search
    search.cut, listed = search.cut or len(listed) > LISTED_DIRS, listed[:LISTED_DIRS]
    if "/" not in prefix[0]:  # a plugin's own skill or command
        for root, rest, source in _plugin_matches(name, limited, project):
            inner = rest.split(":")[:-1]
            marks = _marks(search)
            # With no limit an installed plugin's command matters only for an effort note, which its file name gives.
            named = _named_commands(root, rest, search, colon=True) if limited or source == "project" else []
            hits = [(path, source) for path, _ in _in_plugin(root, leaf, search, whole=rest if inner else None)
                    + _plugin_commands(root, inner, leaf, search) + named]
            _inside_plugin(search, root, hits, marks)
            # Without the mod, only a plugin Claude Code surely loaded holds the name over a skill elsewhere of that `name`.
            shadowed = shadowed or any(path not in search.guessed for path, _ in hits) and (
                not limited or held or root == cfg.PLUGIN_ROOT or _answers(root, name[:len(name) - len(rest) - 1], project))
            found += hits
    for bucket in _synced(search) if limited and prefix == [SYNCED] else ():
        found += _in_skills(bucket, leaf, "synced", search)
    # Measured on 2.1.350 and 2.1.351: a skill of an added folder whose plain name another one has is called `folder:skill`, or
    # `parent/folder:skill` where two folders share a name.
    for folder in (*added, *listed):
        for i in range(1, len(prefix) + 1):
            if _ends_in(folder, ":".join(prefix[:i])):
                found += _commands(folder / ".claude" / "commands", prefix[i:], leaf, "user", search)
                found += _in_skills(folder / ".claude" / "skills", leaf, "user", search,
                                    whole=":".join([*prefix[i:], leaf]) if prefix[i:] else None)
    beside = [(folder / ".claude", "user") for folder in listed]
    for base, source in command_bases + beside:
        found += _commands(base / "commands", prefix, leaf, source, search)
    if all(map(_safe, below)):
        for folder in folders:  # a skills folder below the folder, as `apps/web:deploy` names one
            found += _in_skills(folder.joinpath(*below) / ".claude" / "skills", leaf, "project", search)
    mark = len(search.looked)
    for base, source in skill_bases + beside:  # a skill whose folder or `name` has the colon in it
        found += _in_skills(base / "skills", leaf, source, search, whole=name)
    # Claude Code runs the plugin's own over a project skill whose `name` gives the colon name, though not over a skill
    # folder of exactly that name, which `_colon_gone` checks.
    search.broad = set(search.looked[mark:]) - set(search.looked[:mark])
    walks = not NO_NESTED.search(name)
    for skills in _nested(folders, search, added) if walks else ():
        hits = _in_skills(skills, leaf, "project", search, whole=name)
        search.below, found = search.below or bool(hits), found + hits
    shadowed = search.answered = shadowed and not search.cut
    # Measured on 2.1.351 and 2.1.352: a plugin's own skill and a project command run over a nested `dir:skill`.
    if loads is not False and not shadowed and (walks or all(map(_safe, below))):
        path = [] if walks else below
        _recorded(loads, path, leaf, search, found, project, whole=name if walks else None)
        _rows(name, leaf, path, loads, search, project)
    return found, search.cut and not shadowed, search


def _marks(search: _Search) -> tuple[int, int]:
    return len(search.looked), len(search.dropped)


def _inside_plugin(search: _Search, root: Path, hits: list[Found], marks: tuple[int, int]) -> None:
    """Keeps `root` as the plugin folder of the files found in it, of those dropped for their size, and of the folders
    listed since `marks`."""
    search.homes.update((path, root) for path in [*(path for path, _ in hits), *search.dropped[marks[1]:]])
    for folder in search.looked[marks[0]:]:
        search.within.setdefault(folder, root)


def _answers(root: Path, own: str, project: Path) -> bool:
    """Whether Claude Code surely loaded the plugin at `root` as `own` when it started: the only enabled `--plugin-dir`
    or CLAUDE_CODE_PLUGIN_DIRS plugin of that name, or the only install of it that `enabledPlugins` switched on, with no
    such plugin and no managed id of the name ahead of it (plugins/loading.md, "Find where a plugin came from" and "Name
    conflicts")."""
    argv, _, sure = _launch()
    plugins, unread = _unrecorded(project)
    if not argv or not sure or unread:  # arguments it can't read, or a plugin it can't read, may give the name
        return False
    home = store.claude_home()
    # A skills folder's plugin or a synced one ranks below an inline plugin and an install.
    low = {home / "skills", *(Path(f) / ".claude" / "skills" for f in (os.environ.get("CLAUDE_PROJECT_DIR") or project, project))}
    named = [r for r, names in plugins if own in names]
    inline = [r for r in named if r.parent not in low and home / "plugins" / "synced" not in r.parents]
    locked = [key for key in settings.managed_plugins() if key.rpartition("@")[0] == own]
    # A folder with no manifest that holds plugins loads those, not one of its own.
    if root in named and root not in inline or root in inline and not agents.manifest(root) and _with_manifests(root)[0]:
        return False
    if root in inline:
        sure, on = _switch(project, f"{own}@inline")
        return len(inline) == 1 and not locked and sure and on is not False \
            and agents.manifest(root).get("defaultEnabled") is not False
    ids, given = agents.plugin_ids(root), agents.manifest(root).get("name")
    if inline or root not in agents.installed_roots() or any(key not in ids for key in locked) or not (
            given == own or given is None and any(key.rpartition("@")[0] == own for key in ids)):
        return False
    if any(r != root and own in _install_names(r) for r in agents.installed_roots()):
        return False
    return any(_switch(project, key) == (True, True) for key in ids)


def _install_names(root: Path) -> set[str]:
    """The names an installed plugin may go by: its manifest's, else the plugin part of each id it is installed as."""
    given = agents.manifest(root).get("name")
    return {given} if isinstance(given, str) and given else {key.rpartition("@")[0] for key in agents.plugin_ids(root)}


def _switches(project: Path, since: float | None = None, written: frozenset[str] = frozenset(),
              made: tuple[Path, ...] = ()) -> dict | None:
    """`settings.plugin_switches` for this session; None where its `--add-dir` folders aren't known for sure."""
    added, sure = _added(project)
    return settings.plugin_switches(project, added, since, written=written, made=made) if sure else None


def _switch(project: Path, key: str) -> tuple[bool, bool | None]:
    """How `enabledPlugins` sets the plugin id `key`, and whether Claude Code surely started with that: the session start
    recorded the same value, or with no record, no settings file changed since the start."""
    record = agents.recorded_skills()
    began = launch.started(os.environ.get("CLAUDE_PID"))

    def switches() -> dict | None:
        if record:
            return _switches(project)
        made = agents.made_trees()
        return _switches(project, began, frozenset({str(store.claude_home()), *agents.made_around()}), made)
    now = cfg._kept(("switches", project), switches)
    if now is None or key in now and now[key] is None:
        return False, None
    if record:
        then = record.get("switch")
        if not isinstance(then, dict) or (key in then) != (key in now) or then.get(key) != now.get(key):
            return False, None
    return True, now.get(key)


def _named_at_start(path: Path, top: Path, most: int) -> bool:
    """Whether a skill folder's SKILL.md or a command file keeps its plain name: it names no other, loads for its size,
    and it and the folders on the way from `top` are as Claude Code read them at the start."""
    began = launch.started(os.environ.get("CLAUDE_PID"))
    if began is None or not _fits(path, most) or _changed(path, top, began) is not None:
        return False
    skill = path.name == "SKILL.md" and path.parent.parent.name == "skills"
    info = _read(path)
    return info["name_sure"] and info["name"] in (None, path.parent.name if skill else path.stem)


def _exact(folder: Path, entry: str) -> bool:
    """Whether `folder` holds `entry` in that case."""
    try:
        return entry in os.listdir(folder)
    except (OSError, ValueError):
        return False


def _settled(name: str, project: Path, commands: bool) -> bool:
    """Whether what Claude Code runs for the name is a project or personal skill folder, or with `commands` a project
    command file, of exactly the name, read at the start, with nothing changed since in its folder or in one ranked
    above it: then no added folder's or plugin's skill of that `name` runs. Claude Code runs a managed skill over a
    personal one, a personal one over a project's, any of them over an added folder's, and any skill over a command
    (skills.md, "Resolve skills that share a name"). Measured on 2.1.351 and 2.1.352, an `--add-dir` folder's skill also
    runs over a project's command; a listed folder's wasn't probed. A managed skill or command is unprobed, an added or
    listed folder's skill never settles, and no doc ranks a personal command, so none of them settles."""
    began = launch.started(os.environ.get("CLAUDE_PID"))
    if not _safe(name) or began is None:
        return False
    home = store.claude_home()
    projects = [folder / ".claude" for folder in _outside(cfg.skill_folders(project), project)]
    managed = [Path(settings.MANAGED_SETTINGS[0]).parent / ".claude"] if settings.MANAGED_SETTINGS else []
    added = [folder / ".claude" for folder in (*added_folders(project), *_beside(project, True)[:LISTED_DIRS])]
    ranks = [[(base, False) for base in managed], [(home, True)], [(base, True) for base in projects],
             [(base, False) for base in added]]
    kinds = ["skills"] * 4
    if commands:
        ranks = ranks + [[(base, False) for base in managed], [(home, False)], [(base, True) for base in projects]]
        kinds = kinds + ["commands"] * 3
    for rank, kind in zip(ranks, kinds):
        entry, file, most = (name, Path(name, "SKILL.md"), SKILL_BYTES) if kind == "skills" else \
            (f"{name}.md", Path(f"{name}.md"), FILE_BYTES)
        holders = [(base, settles) for base, settles in rank if _exact(base / kind, entry)
                   or kind == "commands" and _exact(base / kind, name)]
        # Measured on 2.1.351 and 2.1.352: in one folder, a skill folder of the name runs over one whose `name` gives it.
        if any(_stirred(base / kind, kind, [name], base, began)[0] is not None
               for base, settles in rank if (base, settles) not in holders):
            return False
        if holders:
            return all(settles and _exact(base / kind, entry) and _named_at_start(base / kind / file, base, most)
                       for base, settles in holders)
    return False


def _infos(path: Path, search: _Search) -> list[dict]:
    """What the skill file says, and for a command that a plugin's manifest maps, what it says with the map's text and the
    map's model, which Claude Code runs over the file's, trimmed, one of blanks naming none (measured on 2.1.351)."""
    found = []
    for text, model in search.forms.get(path, [(None, None)]):
        info = _read(path, search if text is None else None, text=text)
        named = (model or "").strip(cfg._JS_SPACE)
        inherits = named.lower() == "inherit"
        found.append({**info, "model": None if inherits else named or None, "inherits": inherits} if model else info)
    return found


_RETRY_PRONE = re.compile(r"^(?:model|agent|name):[^\n]*?(?:[{}\[\]*&#!|>%@`]|: )", re.M)


def _read(path: Path, search: _Search | None = None, text: bytes | None = None) -> dict:
    """What a skill file says about a fork, and whether this reader is sure of it (`sure`): not when the frontmatter has a
    shape this reader can't follow, or a `context`, `model` or `agent` it can't tell the value of. `search` pays for
    reading it, and keeps what it read. `text` is read in place of the file."""
    if search is None or text is not None:
        return _read_file(path, search, text)
    if path not in search.read:
        search.read[path] = _read_file(path, search)
    return search.read[path]


def _read_file(path: Path, search: _Search | None = None, text: bytes | None = None) -> dict:
    raw = store.read_head(path, agents.HEAD_BYTES) if text is None else text[:agents.HEAD_BYTES]
    if search is not None and raw is not None:
        front = raw.find(b"\n---", 3) % (len(raw) + 1)  # the frontmatter, or the whole head when it doesn't close
        search.work -= 1000 + 64 * front + 512 * raw.count(b"\n", 0, front)
    unsure = {"fork": False, "model": None, "inherits": False, "agent": None, "name": None, "effort": None, "sure": False,
              "name_sure": False}
    if raw is None:
        return unsure
    head = raw.decode("utf-8-sig", "replace")
    if not agents._OPEN.match(head):
        return {**unsure, "sure": True, "name_sure": True}
    text = agents.frontmatter(head)
    if text is None:  # Claude Code reads a short file with no close as plain text
        sure = len(raw) < agents.HEAD_BYTES
        return {**unsure, "sure": sure, "name_sure": sure}
    # Where YAML can't read the frontmatter, the retry may take a model, agent or name whole, as `haiku # c`. It quotes
    # only a value that holds a YAML indicator, so most files skip the full read.
    keys, retried = ("model", "agent", "name"), set()
    if _RETRY_PRONE.search(text):
        if search is not None:
            search.work -= 1024 * text.count("\n")  # the full read costs about this much again per line
        retried = agents.rewritten(*agents._shape(text), keys) & set(keys)
    (context, c), (model, m), (agent, a), (name, n), (effort, e) = (
        (None, False) if key in retried else agents._scalar(text, key)
        for key in ("context", "model", "agent", "name", "effort"))
    plain = not agents._odd_shape(text)
    inherits = (model or "").lower() == "inherit"
    level = (effort or "").lower() if e and plain else None
    return {"fork": context == "fork", "model": None if inherits else model, "inherits": inherits, "agent": agent,
            "name": name, "effort": level if level in cfg.EFFORTS else None, "sure": c and m and a and plain,
            "name_sure": n and plain}
