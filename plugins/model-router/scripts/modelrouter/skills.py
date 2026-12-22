"""A skill with `context: fork` starts a subagent on its own `model`, or its agent's, and no Agent call carries either
(skills.md, Run skills in a subagent), so the hook on the Skill tool holds that model to the user's limits. It can only
refuse the call: a Skill call has no model to rewrite."""
from __future__ import annotations

import functools
import itertools
import json
import math
import os
import re
import stat
import sys
import time
from collections import deque
from collections.abc import Callable, Iterable
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from . import agents, launch, settings, store, transcript
from . import config as cfg

if TYPE_CHECKING:
    from .router import Facts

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
# The skills Claude Code 2.1.351 and 2.1.352 bundle, which run over a nested skill of the name while bundled skills are
# on, each with the variables that also turn it off. Left out, since a nested copy runs once they are off (measured):
# workflow-authoring, off with workflows (`disableWorkflows`, a variable or the account's plan), and plugin-authoring, a
# built-in plugin that `enabledPlugins` turns off, which no reader here covers.
BUNDLED: dict[str, tuple[str, ...]] = {
    "dataviz": (), "update-config": (), "keybindings-help": (), "code-review": (), "simplify": (),
    "fewer-permission-prompts": (), "run": (), "init": (), "security-review": (), "loop": ("CLAUDE_CODE_DISABLE_CRON",),
    "claude-api": ("CLAUDE_CODE_DISABLE_CLAUDE_API_SKILL",)}
# Of those, the ones that fork, as a skill with no model or agent does: on the session's model, or the one
# CLAUDE_CODE_SUBAGENT_MODEL or a general-purpose agent file names (measured on 2.1.351 and 2.1.352).
FORKS = frozenset({"code-review"})
# Bundled skills Claude Code offers only where a setting, a feature or the account turns them on.
GATED = frozenset({"workflow-authoring", "plugin-authoring", "schedule", "claude-in-chrome", "claude-approvals",
                   "eval-builder", "steward", "ship-local"})
# The listing lines of the gated skills that run inline and outrank a nested copy, measured on 2.1.351 and 2.1.352.
GATED_LINES = {
    "workflow-authoring": "- workflow-authoring: Reference for writing a Workflow tool script (script API and gotchas, "
                          "resume, quality patterns, worked examples). Load before authoring a script for a workflow the "
                          "user already opted into; it does not itself authorize running one.",
    "plugin-authoring": "- plugin-authoring: Make a mod: a change to Claude's own interface or behaviour, such as a theme, "
                        "a panel or pane that stays beside the chat and updates, a band, status line, toast, slash command, "
                        "or hook on tool calls. Use to make, change or debug a mod or its hooks module.",
    "schedule": '- schedule: Create, update, list, or run cloud scheduled tasks (formerly "routines"): each starts a cloud '
                "agent on a cron schedule or once at a set time. - When the user wants to schedule a recurring cloud agent, "
                "set up automated tasks, create a cron job for Claude Code, or manage their cloud scheduled tasks (people "
                'may still call them "routines"). Also use when the user wants a one-time scheduled run ("run this once at '
                '3pm", "remind me to check X tomorrow").'}
_FORK_INFO = {"fork": True, "model": None, "inherits": False, "agent": None, "name": None, "effort": None, "sure": True,
              "name_sure": True, "conditional": False, "aliased": False, "manual": False}
# Measured on 2.1.351 and 2.1.352: Claude Code offers no nested skill by a `name` with a character other than a space
# right after a colon (a tab and a non-ASCII letter included), and none whose folder name has a colon.
NO_NESTED = agents._Lazy(r":[^ ]")
# Windows Python reads no status change time, so a rename in a folder shows only in that folder's own write time.
WRITE_TIMES = os.name == "nt"
# Off Windows, where junctions are unmeasured, a start skill or command reached through links counts where they lead,
# in LINK_HOPS or fewer, to a regular file outside DEVICES. Macos follows 32 links in one path and Linux 40.
LINKS_FOLLOWED = os.name != "nt"
LINK_HOPS = 8
DEVICES = ("/dev", "/proc", "/sys")
# Where the transcript can date the copy of a nested skill Claude Code loaded, see `_nested_copy`: not on Windows, where
# the times that show a folder swapped in aren't read.
LOAD_RECORDS = os.name != "nt"
LOAD_BYTES = 64 << 20  # transcript bytes read for one lookup, a main transcript and its subagents' together
LOAD_FILES = 500  # subagent transcripts read
LOAD_MARGIN = 2.0  # seconds before the load a skill file's times must be, for file times kept in whole seconds
# File systems whose times this machine's own clock sets.
LOCAL_DISKS = frozenset({"apfs", "hfs"} if sys.platform == "darwin" else {
    "ext2", "ext3", "ext4", "xfs", "btrfs", "zfs", "f2fs", "bcachefs", "tmpfs", "overlay"}
    if sys.platform.startswith("linux") else ())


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
        self.strict = ""  # why only the mod can hold the name: "nested", "named" or "qualified", see `_unseen`
        self.doubt: tuple[Path, str] | None = None  # a file that would hold the name, and the DOUBTS key of why it may not
        self.doubts: list[tuple[Path, Path, bool, str]] = []  # each such file: its .claude folder, path, skill, key
        self.shadowed = False  # a start, personal or --add-dir copy Claude Code surely offers holds the bare name
        self.active = False  # with no limit, a start skill the listing shows active past its `paths` holds the bare name
        self.fresh = ""  # with no limit, "wait" or "restart" where a copy that would hold the name isn't read yet
        self.fresh_at: Path | None = None  # that copy
        # With no limit, each start or main checkout copy found: whether Claude Code watches its folder, and `_unloaded`.
        self.copies: dict[Path, tuple[bool, str]] = {}
        self.held: dict[Path, list[dict]] = {}  # each copy of such a file Claude Code may run that isn't the file now
        self.ghosts: set[Path] = set()  # such files gone or renamed since the start, judged only by `held`
        self.unknown: dict[Path, str] = {}  # such files whose copy Claude Code runs the hook can't know: the advice
        self.stuck: set[Path] = set()  # such files whose wait could repeat, so the advice is a restart, see `_wait`
        self.observed: dict[str, dict] = {}  # what to keep of the copies seen, see `_observed`
        self.bundled = False  # else a bundled skill that is on holds it
        self.anchored: set[Path] = set()  # a nested skill file and folder the transcript dates, see `_nested_copy`
        self.unloaded: tuple | None = None  # why the transcript can't date a nested copy, for the refusal
        self.resumed = False  # the transcript's listing of the name is an earlier process's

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
_PLAIN_RULE = agents._Lazy(r"[ -Z^-~]+")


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
    """Whether the prompt is a command the user typed that may be a skill: of Claude Code's own commands, only a bundled
    skill that forks is held."""
    name, source = hook_input.get("command_name"), hook_input.get("command_source")
    return hook_input.get("hook_event_name") == "UserPromptExpansion" and hook_input.get("expansion_type") == "slash_command" \
        and isinstance(name, str) and (source not in ("builtin", "bundled") or source == "bundled" and name.strip() in FORKS)


def typed(hook_input: dict, snap: settings.Snapshot) -> dict | None:
    """The UserPromptExpansion answer for a command the user typed: a skill typed that way runs with no tool call, so no
    Skill hook sees it. It is blocked only where its fork runs outside the limits the user set; typing it is a choice the
    session's own model doesn't limit. The reason is shown to the user, so it speaks to them."""
    from . import session
    name = hook_input.get("command_name")
    if not typed_command(hook_input):
        return None
    limited = bool(snap.options.cap or snap.options.floor)
    # A bundled fork is left to the mod's step guard, and runs as written with no limit.
    if hook_input.get("command_source") == "bundled" and (
            not limited or session.mod_runs(hook_input.get("session_id"), snap.options)):
        return None
    out = _check(name.strip(), hook_input, snap, hook_input.get("command_source") == "bundled")  # notes a skill's `effort` too
    if not limited:
        return None
    reason = ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason")
    return {"decision": "block", "reason": _you(reason)} if reason else None


def _you(text: str) -> str:
    """A refusal written for the model, as the user reads it: "Ask the user to change X, or to change Y" becomes "Change X,
    or change Y", and what "the user set" is what you set."""
    text = re.sub(r"Ask the user to (\w)", lambda m: m.group(1).upper(), text)
    return text.replace(", or to ", ", or ").replace("the user set", "you set")


def _check(name: str, hook_input: dict, snap: settings.Snapshot, bundled: bool = False) -> dict | None:
    """The refusal for a skill call or a typed skill, else None. `bundled` is a typed command Claude Code says is its
    bundled skill, so no other copy can take the name."""
    from . import router, session
    options = snap.options
    if options.mode != "auto" or not name:
        return None
    limited = bool(options.cap or options.floor)
    if len(name) > 400:
        return _deny(f"the skill's name is over 400 characters, too long for the router to look up which model its "
                     f"subagent runs on, so it can't run. Ask the user to {NO_LIMIT} to run it.") if limited else None
    # The name as the refusal shows it: never a control character. A space after a colon is kept.
    label = cfg.plain(name, None) or (name if len(name) <= 100 and cfg.plain_path(PurePosixPath(name)) == name else None)
    skill, it = (f"the skill {label}", label) if label else ("the skill", "it")
    reg, bound = snap.registry, None
    facts = router.Facts(agent=name, tool_input={}, usable=[], runs=snap.runs, moved_by=snap.moved_by)
    mod = limited and session.mod_runs(hook_input.get("session_id"), snap.options)
    guarded = mod and _guarded(snap, facts)
    try:
        files, cut, search = ([], False, _Search()) if bundled else \
            _files(name, snap.project, limited, None if limited else time.monotonic() + OPEN_SECONDS, limited, mod, snap.read,
                   hook_input.get("transcript_path"))
    except UnicodeError:
        files, cut, search = [], False, _Search()  # a name that no folder can hold
    _keep_observed(search.observed)
    if limited and not mod and not bundled and search.strict in ("nested", "qualified"):
        files = _nested_copy(name, files, search, hook_input.get("transcript_path"), snap)
    if limited and not mod and not bundled and search.strict == "nested" and name in GATED_LINES \
            and hook_input.get("hook_event_name") != "UserPromptExpansion":
        _gated_listed(name, files, search, hook_input.get("transcript_path"))
    read, agent_files = [], []
    # A typed command says which copy Claude Code expanded.
    expanded = hook_input.get("hook_event_name") == "UserPromptExpansion" and not bundled

    def judged(path: Path) -> list[dict]:
        """With no limit, a start or main checkout file as it is and each other copy of it Claude Code may still run."""
        now = [] if path in search.ghosts else _infos(path, search)
        return now if expanded else [*now, *search.held.get(path, ())]
    # Claude Code keeps running a nested copy it loaded though its file changes or goes. It reads a start copy again
    # only at a reload, about 4 seconds after a change in a folder it watches, or 0.3 seconds after Claude's own write in
    # a skills folder (measured on 2.1.351 and 2.1.352). With no limit the hook holds a nested copy once it refused the
    # file, and a start copy without a session start record too.
    # A start copy the listing shows active past its `paths`, or one Claude Code has read that settles the name, runs over
    # every such copy.
    if expanded and not limited:  # a typed skill runs, so no wait was asked for
        _end_waits([*(path for path, _ in files), *search.copies])
    kept = _kept_copy(name, files, snap.project, hook_input.get("transcript_path"), skill, it) \
        if not limited and not expanded and not search.active and not search.shadowed else None
    if kept:
        return _deny(kept)
    unknown = next((path for path, _ in files if path in search.unknown), None) if not expanded else None
    if unknown is not None:
        return _deny(_unread_copy(search.unknown[unknown], unknown, skill, it, snap.project,
                                  unknown in search.ghosts or not os.path.lexists(unknown), unknown in search.stuck))
    if mod or not limited:
        files = _one_package(name, files, search, snap.project, hook_input.get("transcript_path"))
    entries = ((path, source, info) for path, source in files for info in judged(path))
    passed = search.shadowed and not expanded and any(_read(path)["manual"] for path, _ in files)
    # Without the mod, Claude Code's bundled fork is held as a skill that names no model or agent is. Only a start,
    # personal or --add-dir skill or command runs over it, and on a Skill call not one that sets disable-model-invocation;
    # a plugin's skill doesn't (measured on 2.1.351 and 2.1.352).
    if limited and not mod and name in FORKS and not expanded and (
            bundled or (not search.shadowed or passed) and not _set("CLAUDE_CODE_DISABLE_BUNDLED_SKILLS")):
        entries = itertools.chain(entries, [(None, "bundled", _FORK_INFO)])
    for path, source, info in entries:
        if path is None:
            owner, shown, nested, copy = f"Claude Code's bundled {it}", "", False, None
            names = "the model a general-purpose agent file or CLAUDE_CODE_SUBAGENT_MODEL names"
        else:
            read.append(info)
            owner = skill
            shown = _shown(path, snap.project) if source == "project" else \
                cfg.plain(f"{path.parent.name}/{path.name}", None) or "a skill file"
            names, renew = f"the model the skill or its agent names ({shown})", ""
            nested = not limited and not expanded and source == "project" \
                and _nested_rel(path, snap.project, False) is not None
            copy = search.copies.get(path) if not limited and not expanded else None
            if path in search.anchored:
                renew = RENEW
                names += renew
        if not info["sure"]:
            if limited:
                full = (source != "project" and cfg.plain(path.as_posix(), None)) or shown
                why = (f"the skill file {full}, whose name the router can't read, may be {skill}, and the router can't "
                       f"tell which model its subagent runs on, so {it} can't run" if path in search.guessed else
                       f"the skill file {full} can't be read here, so the router can't tell which model its subagent "
                       f"runs on, and {it} can't run")
                return _deny(f"{why}. Ask the user to fix the frontmatter of {full}, or to {NO_LIMIT}.")
            continue
        if not info["fork"]:
            continue
        if snap.unread and (limited or source == "project"):
            return _deny(router.unread_line(snap.unread, f"{owner} can't run", limited, snap.start))
        agent = info["agent"] or "general-purpose"
        managed = Path(settings.MANAGED_SETTINGS[0]).parent if settings.MANAGED_SETTINGS else None
        added, sure = _added(snap.project)
        # An agent file changed since the session started may not be what Claude Code runs; that matters under a limit.
        # A plugin agent's name may reach more than one file, and the router can't tell which Claude Code took.
        above = agents.above_project(agent, managed, _launch()[0], snap.project, limited)
        # A plugin sent over a stream-json input replaces the agents of an installed or --plugin-dir plugin of its name,
        # though not one a managed source or --agents gives (measured on 2.1.351 and 2.1.352). A model the skill names
        # runs over the agent's own.
        own = info["inherits"] or info["model"] and not options.force
        # Only a `general-purpose` file moves a fork that names no agent, and the mod's guard holds whichever copy runs.
        since = launch.started(os.environ.get("CLAUDE_PID")) if limited and not (
            guarded and agent == "general-purpose") else None
        if limited and not mod and not above and not own and _plugin_style(agent) \
                and agent.partition(":")[0] != cfg.PLUGIN_NAME and "stdin" in _unrecorded(snap.project)[1]:
            who = f"the agent {cfg.plain(agent, None)}" if cfg.plain(agent, None) else "its agent"
            return _deny(f"this session reads its input as stream-json, as the Agent SDK and the IDE extensions do, "
                         f"and a plugin sent over that input may hold {who} that {owner} forks to, which the router "
                         f"can't read, {MOD}, so {it} can't run. Ask the user to {LET_MOD}, or to {NO_LIMIT}.")
        each = [(above, None, None)] if above else agents.find_each(
            agent, snap.project, every=True, added=added[:ADD_DIRS], listed=_beside(snap.project, limited)[:LISTED_DIRS],
            after=since, start=Path(os.environ.get("CLAUDE_PROJECT_DIR") or snap.project) if limited and not guarded else None,
            first=_session_roots(agent, snap.project) if limited else ()) if sure or not limited else []
        for definition, file, root in each or [(agents.unseen(agent), None, None)]:
            if file is not None and root is not None:
                search.homes[file] = root
                agent_files.append(file)
            if agents.blind(definition) and not own or definition.get("unsure_arguments"):
                if limited and definition.get("unsure_arguments"):
                    return _deny(f"{owner} forks to an agent, and this session's launch arguments can't be read for sure, as "
                                 f"in a `--bg` session or one started with `--args-from-env` on Windows, so the router can't "
                                 f"tell which agents they give it, and {it} can't run. Ask the user to run it with no max_tier "
                                 "or min_tier set in /config, or in a session started without --bg or --args-from-env.")
                if limited:
                    who = f"the agent {cfg.plain(agent, None)}" if cfg.plain(agent, None) else "its agent"
                    return _deny(f"{owner} forks to {who}, which can't be found or read here, so the router can't tell "
                                 f"which model it runs on, and {it} can't run. Ask the user to add {who} or fix its file (and restart "
                                 f"Claude Code if the file changed after this session started), or to {NO_LIMIT}.")
                continue
            # `model: inherit` on the skill is the session's model, ahead of the agent's own and the force variable.
            closed = _closed(snap, info["model"], definition.get("model"), options.subagent_model) \
                if limited and not guarded else frozenset()

            def runs(lists: frozenset[str]) -> str:
                return router.claude_code_runs(reg, info["model"], {"name": agent, **definition}, options.subagent_model,
                                               options.force, lists, None, frozenset(), facts)
            base, shut = router.SESSION if info["inherits"] else runs(frozenset()), None
            # The session may not load the file that sets a list, so the model named has to fit the limits as well.
            if closed and base in reg.models and not router._bounds(reg, options, base) and runs(closed) != base:
                base, shut = runs(closed), reg.family(_named(info, definition, options))
            caller = hook_input.get("model") if hook_input.get("agent_id") else None
            if base == router.SESSION:
                if hook_input.get("agent_id") and guarded:
                    continue
                from . import spawn
            # In a subagent the hook input names the model the caller runs on, and the fork runs on that same one.
            parent = None if base != router.SESSION else reg.family(caller) or snap.placed(caller) if caller else \
                spawn.shared(hook_input, snap)[0]
            if base == router.SESSION and not info["inherits"]:
                base = router.explore_under_fable(reg, facts, options, {"name": agent, **definition}, parent, base)
                if base is None:
                    if limited:
                        return _deny(f"{owner} forks to the built-in Explore, and the router can't tell which model it runs on "
                                     f"from a Fable session on this provider, so it can't hold it to the max_tier or min_tier the "
                                     f"user set and {it} can't run. Ask the user to {NO_LIMIT}.")
                    continue
            if base == router.SESSION:
                if parent is None and guarded:  # the mod reads more, and holds a name it can't place either
                    continue
                why = "" if not limited else router.session_line(reg, facts, options, parent) if not caller or not parent else \
                    f"{parent}, {where}" if (where := router._bounds(reg, options, parent)) else ""
                if why:
                    fix = (f"name a model or an agent in the skill ({shown}){renew}, or to change the session's model, "
                           "or max_tier or min_tier in /config") if path and not (caller and parent) else \
                        f"name a model or an agent in the skill ({shown}){renew}, or to change max_tier or min_tier in /config" \
                        if path else \
                        f"change the session's model, or max_tier or min_tier in /config, or to {LET_MOD}" if parent and not caller else \
                        ("set CLAUDE_CODE_SUBAGENT_MODEL, or the model of a general-purpose agent file, to one inside max_tier "
                         f"and min_tier, or to {LET_MOD}, or to {NO_LIMIT}")
                    if not path and search.doubt is not None and search.doubt[1] == "changed":
                        # A restart offers the start copy again, which runs over the bundled skill.
                        fix += f", or to {NEW_SESSION} to run {_shown(search.doubt[0], snap.project)} instead"
                    if not parent and not hook_input.get("agent_id"):
                        fix += ". If the session's model has a name of your own, set session_family there to its family"
                    runs = "the model of the agent that called it" if caller and parent else \
                        "the session's model" if parent else "the model of the session or agent that called it"
                    return _deny(f"{owner} forks a subagent that runs on {runs}, {why}, so it can't run"
                                 f"{f': the model lists in settings close {shut}' if shut else ''}. Ask the user to {fix}.")
                continue
            plan = options.subagent_model if shut else _named(info, definition, options)
            if limited and isinstance(plan, str) and plan.strip().lower().split("[")[0] == "opusplan":
                # Claude Code runs it on `opus` in plan mode and on `sonnet` in any other.
                low = router.runs_as(reg, facts, "sonnet") or "sonnet"
                fits = low in reg.models and not router._bounds(reg, options, low)
                if guarded and fits and hook_input.get("permission_mode") not in (None, "plan"):
                    continue
                base = base if mod or fits else low
            if base not in reg.models:
                if limited:
                    return _deny(f"{owner} forks a subagent on {cfg.plain(base, 'a model')}, which the registry can't "
                                 f"place, so it can't be held to the max_tier or min_tier the user set and {it} can't run. "
                                 f"Ask the user to change {names}, or to {NO_LIMIT}.")
                continue
            where = router._bounds(reg, options, base)
            if not where and not limited and source == "project":
                from . import spawn
                bound = spawn.shared(hook_input, snap)[2] if bound is None else bound
                where = f"above the session's model ({bound}), the most a project's skill runs on with no max_tier set" \
                    if bound and reg.stronger(base, bound) else ""
            if where:
                if definition.get("source") == "user" and definition is not each[0][0]:
                    names += (f" or in the user's own agent file of the name {cfg.plain(agent, 'its agent has')}, which Claude Code "
                              "runs over the project's until that one's folder is trusted")
                named = options.subagent_model if shut else _named(info, definition, options)
                moved = router._moved_text(reg, facts, named)
                if info.get("held"):
                    return _deny(_held_line(info, path, skill, it, f"{cfg.plain(named, None) or base if moved else base}"
                                            f"{moved}", where, snap.project,
                                            path in search.ghosts or not os.path.lexists(path),
                                            session.mod_runs(hook_input.get("session_id"), options)))
                # With no limit, a resumed session lists no `paths` copy again: only a load row or a new session shows it.
                again = not limited and search.resumed and bool(search.doubts)
                if nested:
                    names += RENEW_ANY
                    _note_refused(path, name)
                elif copy is not None:
                    watch = copy[0] and _told(search, path, copy[1]) != "restart" \
                        and not settings.change_hooked(snap.project, snap.read)
                    names += RENEW_WAIT if watch else RENEW_ANY
                    if path not in search.held:
                        _note_refused(path, name, watch)
                    _end_waits([path])  # refused for its model, not asked to wait
                # The wait or restart advice for another copy that would hold the name, not for this one.
                then = (f", or to type {'/' + label if label else 'its command'} to run it as written, which skips this check"
                        + (_advice(search, snap.project, skill) if search.fresh_at != path else "") if not limited else
                        " (a skill call has no model to raise)" if where.startswith("below") else "")
                held = (f" This session was resumed, and a resumed session lists no skill again that its earlier run "
                        f"listed, so the router can't tell whether {_shown(search.doubts[0][1], snap.project)}, which its "
                        f"`paths` key holds back until a matching file is worked on, holds {it} now. Ask the user to "
                        f"{NEW_SESSION}, and work on a matching file first, or to" if again and nested else " Ask the user to")
                return _deny(f"{owner} forks a subagent on {cfg.plain(named, None) or base if moved else base}{moved}, "
                             f"{where}, so it can't run.{held} change {names}, or max_tier or min_tier in /config{then}.")
        # Without a start record, Claude Code may still run a copy from before the change, which the router can't read.
        if copy is not None and copy[1] and path not in search.held and not info.get("held"):
            return _deny(_unread_copy(_told(search, path, copy[1]), path, skill, it, snap.project, stuck=path in search.stuck))
    if limited and not mod and not bundled:
        seen = [*(path for path, _ in files), *agent_files]
        unheld = _beside_own(name, skill, it, seen, search, snap.project) \
            if _plugin_style(name) and name.partition(":")[0] == cfg.PLUGIN_NAME else \
            _unheld(name, skill, it, seen, search, snap.project)
        if unheld:
            return _deny(unheld)
    deep = [path for path, why in settings.unread_files(snap.project, ["local"], snap.read) if why == settings.DEEP] \
        if limited and not read and not bundled else []
    if deep:
        return _deny(f"no file of {skill} was found, and {settings.shown(deep[0], snap.project)} can't be read ({settings.DEEP}), so "
                     f"the router can't tell whether a folder it lists in additionalDirectories holds one, and {it} can't run. "
                     "Ask the user to fix the file.")
    if cut and limited and not guarded:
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
                     f"{NO_LIMIT}.")
    levels = {info["effort"] for info in read}
    if (read and not cut and len(levels) == 1 and None not in levels and all(i["sure"] and not i["fork"] for i in read)
            and not hook_input.get("agent_id")):
        session.note_turn(hook_input, levels.pop())
    if not limited:
        _end_waits([*(path for path, _ in files), *search.copies])
    return None


def _guarded(snap: settings.Snapshot, facts: Facts) -> bool:
    """Whether the mod's step guard, where the mod runs, holds every fork to the limits. It leaves a request alone on a
    model a subagent variable may pin past them and, with no max_tier, on one it can't place."""
    from . import router
    reg, options = snap.registry, snap.options
    pins = [pin for pin in (options.subagent_model, options.workflow_model) if pin and pin.strip().lower() != "inherit"]
    return options.cap is not None and all(runs in reg.models and not router._bounds(reg, options, runs)
                                           for runs in (router.runs_as(reg, facts, pin) for pin in pins))


def _closed(snap: settings.Snapshot, *names: str | None) -> frozenset[str]:
    """The families availableModels and deniedModels close to a fork, but for one an exact ID in `names` still runs on."""
    reg, lists = snap.registry, snap.listed
    if lists.allow is None and lists.deny is None:
        return frozenset()
    closed = frozenset(reg.models) - lists.permitted(reg, frozenset(), snap.list_ids)
    return closed - {family for name in names if isinstance(name, str) and (family := reg.family(name)) in closed
                     and name.strip().lower() != family and lists.lists_permit(reg, family, name)}


def _nested_rel(path: Path, project: Path, dated: bool = True) -> str | None:
    """For a skill file in a nested folder below the start folder, that folder, relative to the start folder; None for
    any other file, and with `dated` on Windows, where no load is read."""
    start, holder = _start(project), path.parent.parent.parent.parent
    if dated and not LOAD_RECORDS or path.name != "SKILL.md" or path.parent.parent.name != "skills" \
            or path.parent.parent.parent.name != ".claude" or start not in holder.parents:
        return None
    rel = cfg.plain_path(PurePosixPath(holder.relative_to(start).as_posix()))
    return rel if rel and _relative(rel) else None


def _nested_load(path: Path, project: Path, log_path: object) -> tuple[str, float] | None:
    """For a skill file in a nested folder that this process's transcript shows Claude Code loaded: the folder, relative
    to the start folder, and the time from which a change counts, the load row's own less the margin where its turn
    can't be found. None for any other file."""
    rel = _nested_rel(path, project)
    log = _log(log_path, launch.started(os.environ.get("CLAUDE_PID"))) if rel else None
    load = _load_row(log, path.parent.name, rel, path.parent.parent) if log is not None else None
    if not isinstance(load, tuple):
        return None
    before = _load_start(load, path)
    return rel, load[2] - LOAD_MARGIN if before is None else before


def _load_start(load: tuple[transcript.Marked, int, float], path: Path) -> float | None:
    """When a change to the skill file at `path` counts as made after the load row `load`. Claude Code reads the folder
    after the step whose tool results the row follows (measured on 2.1.351 and 2.1.352), so from that step's last
    result, where the file's time shows the disk keeps parts of a second. Else from the turn's start, or the prompt's
    for an @-mention, less a margin for file times kept in whole seconds. None where neither can be found."""
    marked, at, _ = load
    try:
        fine = os.lstat(path).st_mtime_ns % 1_000_000_000 != 0
    except (OSError, ValueError):
        fine = False
    after = marked.result_time(at) if fine else None
    if after is not None:
        return after
    turn = marked.turn_start(at)
    return None if turn is None else turn - LOAD_MARGIN


REFUSED_FILE = "refused-skills"
KEPT_REFUSED = 64  # skill files one Claude Code process keeps, the latest


def _gone(part: str, written: float) -> bool:
    """Whether the Claude Code process a part of a per-process file is named for ended, or its pid now names a later one."""
    began = launch.started(part.split("-", 1)[0])
    return began is None or written < began - 1


def _refused(name: str, found: set[str], project: Path) -> list[tuple[Path, float, bool]]:
    """The skill files this Claude Code process's Skill hook refused as running above the session's model, with no limit
    set, that the lookup found (`found`) or that were called `name` or `folder:name`, each with when it refused them and
    whether Claude Code watches its folder."""
    pid = os.environ.get("CLAUDE_PID")
    entry = store.load_part(REFUSED_FILE, pid)
    kept = entry.get("files")
    if not isinstance(kept, dict):
        return []
    *prefix, leaf = name.split(":")
    hits = []
    for key, value in kept.items():
        if not isinstance(value, dict) or not isinstance(value.get("at"), (int, float)):
            continue
        # A copy refused as `folder:name` didn't hold the bare name, so for that it counts only where the lookup finds it.
        named = len(prefix) < 2 and value.get("name") == leaf and (
            _nested_rel(Path(key), project, False) == prefix[0] if prefix else not value.get("qualified"))
        if key in found or named:
            hits.append((Path(key), float(value["at"]), value.get("watched") is True))
    return hits if hits and agents._same_start(entry, launch.started(pid)) else []


def _kept_copy(name: str, files: list[Found], project: Path, log_path: object, skill: str, it: str) -> str | None:
    """Why the call can't run where this process's hook refused a nested or start skill file for it and the file changed,
    went or lost the name after that: Claude Code keeps any copy it loaded, and a copy in a folder it watches until it
    reads the change. Else None, as where the transcript shows Claude Code first loaded the file after the refusal and
    it is unchanged since then."""
    found = {str(path) for path, _ in files}
    for path, at, watched in _refused(name, found, project):
        try:
            own = os.lstat(path)
        except (OSError, ValueError):
            own = None
        # A file time kept in whole seconds may read as before the refusal it came after.
        changed = own is not None and _changed_since(path, at if own.st_mtime_ns % 1_000_000_000 else at - LOAD_MARGIN)
        if own is None:
            what = "the file was removed or renamed"
        elif changed and str(path) in found:
            loaded = _nested_load(path, project, log_path)
            if isinstance(loaded, tuple) and loaded[1] > at and not _changed_since(path, loaded[1]):
                continue
            what = "the file changed"
        elif changed:
            what = "the file changed"
        elif files and str(path) not in found:
            what = "another skill file took its name"
        else:
            continue
        why = _just_changed(path) if watched else "restart"
        if not why:
            continue
        if why == "wait":
            return (f"the router refused {skill} at {_shown(path, project)} earlier in this Claude Code process, as "
                    f"running above the session's model, and {what} just now, and Claude Code may still run the copy it "
                    f"read before, which the router can't read, so {it} can't run yet. "
                    f"{_again(skill, 'read ' + _shown(path, project))}")
        kept = "Claude Code keeps any copy it loaded" if not watched else (
            "the file keeps changing or its time is ahead of the clock, so Claude Code may still run a copy it read "
            "before")
        return (f"the router refused {skill} at {_shown(path, project)} earlier in this Claude Code process, as "
                f"running above the session's model, and {what} after that, and {kept}, "
                f"which the router can't read, so {it} can't run. Ask the user to {RESTART_ANY}, which drops "
                "the copies it loaded.")
    return None


def _note_refused(path: Path, name: str, watched: bool = False) -> None:
    """Keeps the path of a skill file refused as running above the session's model, when, the name it was called by
    without its folder, whether the call named a folder, and whether Claude Code watches the file's folder, for this
    Claude Code process; a record whose process ended goes."""
    pid = os.environ.get("CLAUDE_PID")
    began = launch.started(pid)
    if began is None or not pid:
        return

    def change(entry: dict) -> None:
        if not (agents._same_start(entry, began) and isinstance(entry.get("files"), dict)):
            entry.clear()
            entry.update(started=began, files={})
        files = entry["files"]
        files.pop(str(path), None)
        files[str(path)] = {"at": store.now(), "name": name.rsplit(":", 1)[-1], **({"qualified": True} if ":" in name else {}),
                            **({"watched": True} if watched else {})}
        for old in list(files)[:-KEPT_REFUSED]:
            del files[old]
    try:
        store.update_part(REFUSED_FILE, pid, change, _gone)
    except OSError:
        pass


def _changed_since(path: Path, before: float) -> bool:
    try:
        own = os.lstat(path)
    except (OSError, ValueError):
        return True
    return any(_after(before, ns) for ns in launch.change_times(own))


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


def agent_at_start(name: str, project: Path) -> dict | None:
    """`agents.at_start`, or None where Claude Code may take the agent from elsewhere or load no project agents: from managed
    settings, `--agents` or a stream-json input, or under arguments that can't be read for sure."""
    began = launch.started(os.environ.get("CLAUDE_PID"))
    if began is None or "project" not in _loads_from() or _over_input()[0]:
        return None
    managed = Path(settings.MANAGED_SETTINGS[0]).parent if settings.MANAGED_SETTINGS else None
    added, sure = _added(project)
    if not sure or agents.above_project(name, managed, _launch()[0], project):
        return None
    return agents.at_start(name, project, added, began)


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


def _plugin_roots(only: str, project: Path, limited: bool = False) -> list[Path]:
    """This plugin's folder, or each installed plugin's that `only` names, from Claude Code's install record, less those
    `_unloaded_installs` gives where another is left. Under a limit that is also one whose manifest gives it the name,
    which can differ from its marketplace's."""
    if only == cfg.PLUGIN_NAME:
        return [cfg.PLUGIN_ROOT]
    roots = agents.installed_roots(only) + [root for root, names, _ in _placed(project) if limited and only in names]
    if limited:
        roots += [root for root in agents.installed_roots() if agents.manifest(root).get("name") == only]
    roots = list(dict.fromkeys(roots))
    return limited and len(roots) > 1 and [root for root in roots if root not in _unloaded_installs(project)] or roots


def _unloaded_installs(project: Path) -> set[Path]:
    """The install folders Claude Code surely loaded nothing from: each record of one is for another repository, or its
    plugin was switched off when the session started. One in a local marketplace loads wherever a setting switches it on,
    whatever repository its record is for."""
    def find() -> set[Path]:
        file = agents.plugins_folder() / "installed_plugins.json"
        began, record = launch.started(os.environ.get("CLAUDE_PID")), agents._load(file).get("plugins")
        if began is None or not isinstance(record, dict) or agents._since(file, began):
            return set()
        loads: dict[Path, bool] = {}
        for key, installs in record.items():
            for install in installs if isinstance(installs, list) else [installs]:
                for root in agents.run_folders(str(key), install) if isinstance(install, dict) else ():
                    if not loads.get(root):
                        off = (False, None) if str(key).partition("@")[2] in agents.local_markets() else (False,)
                        away = len(off) == 1 and _for_another(install, project, began)
                        sure, on = _switch(project, str(key)) if not away and agents.recorded_skills() else (False, None)
                        loads[root] = not (away or sure and on in off)
        return {root for root, may in loads.items() if not may}
    return cfg._kept(("unloaded installs", project), find)


def _placed(project: Path) -> list[tuple[Path, list[str], str]]:
    """The plugins of local marketplaces that a setting switches on, now or at the start, with the names each may go by:
    Claude Code needs no install record for one (measured on 2.1.352, 2.1.354 and 2.1.355). "project" for one in a project
    folder whose settings name its marketplace or switch it on, else "plugin"."""
    def find() -> list[tuple[Path, list[str], str]]:
        found = []
        for key, ours in _placed_keys(project).items():
            for root in agents.run_folders(key, {}):
                given = agents.manifest(root).get("name")
                own = given if isinstance(given, str) and given else key.partition("@")[0]
                inside = ours and any(agents._inside(root, folder) for folder in cfg.project_folders(project))
                found.append((root, [own], "project" if inside else "plugin"))
        return found
    return cfg._kept(("placed", project), find) if agents.local_markets() else []


def _placed_keys(project: Path) -> dict[str, bool]:
    """Each plugin id of a local marketplace that a setting may switch on, and whether the project's own settings bring
    it."""
    then, now = agents.recorded_skills().get("switch"), _switches(project)
    named, brought = settings.project_plugins(project)
    keys = {*(then if isinstance(then, dict) else ()), *(now or ()), *named}
    markets = agents.local_markets()
    if now is None:  # a settings file that can't be read may switch on any
        keys |= {f"{name}@{market}" for market in markets for name in agents.listed_plugins(market)}
    return {key: key in named or key.partition("@")[2] in brought for key in sorted(keys)
            if key.partition("@")[2] in markets
            and not (now is not None and now.get(key) is False and isinstance(then, dict) and then.get(key) is False)}


def _for_another(install: dict, project: Path, began: float) -> bool:
    """Whether an install record is for a project outside this session's repository, whose plugin Claude Code doesn't load
    here. A folder above or below the session's, or gone since the start, may be in its repository."""
    path = install.get("projectPath")
    if install.get("scope") not in ("project", "local") or not isinstance(path, str) or "\0" in path or not os.path.isabs(path):
        return False
    other = Path(os.path.normpath(path))
    if not os.path.lexists(other) and _was_there(other, began):
        return False
    theirs = {other, cfg._resolved(other)}
    for folder in {project, cfg.project_dir()}:
        ours = {Path(os.path.normpath(folder)), cfg._resolved(folder)}
        if any(a == b or a in b.parents or b in a.parents for a in ours for b in theirs) or _same_repository(folder, other):
            return False
    return True


def _same_repository(one: Path, other: Path) -> bool:
    """Whether two folders are in one git repository, a linked worktree of it included, or may be."""
    def top(folder: Path) -> Path | None:
        root = next((f for f in (cfg._resolved(folder), *cfg._resolved(folder).parents) if cfg.has_git(f)), None)
        return root and (cfg.main_checkout(root) or root)
    first, second = top(one), top(other)
    if first is None or second is None:
        return False
    try:
        return os.path.samefile(first, second)
    except (OSError, ValueError):
        return True


def _starts(name: str, own: str) -> bool:
    """Whether `name` calls into the plugin called `own`, whose name may hold a colon."""
    return len(name) > len(own) + 1 and name[len(own)] == ":" and _same(name[:len(own)], own)


def _plugin_matches(name: str, limited: bool, project: Path) -> list[tuple[Path, str, str]]:
    """Each plugin a colon name may call a skill or command of: its folder, the rest of the name past the plugin's, and
    where it comes from. A session's plugin replaces an installed one of its name, but both are searched."""
    first, _, rest = name.partition(":")
    found = [(root, rest, "plugin") for root in _plugin_roots(first, project, limited)]
    if first == cfg.PLUGIN_NAME:
        return found
    named = [(root, names, "project") for root, names in _project_plugins(project)[0]]
    named += [row for row in _placed(project) if row[2] == "project"]
    named += [(root, names, "plugin") for root, names in _unrecorded(project)[0]] if limited else []
    found += [(root, name[len(own) + 1:], source) for root, names, source in named for own in names if _starts(name, own)]
    return list(dict.fromkeys(found))


def _session_roots(name: str, project: Path) -> list[Path]:
    """The folders of the plugins with no install record that a colon name may call into, for its agent."""
    placed = [(root, names) for root, names, _ in _placed(project)]
    return list(dict.fromkeys(root for root, names in [*_project_plugins(project)[0], *_unrecorded(project)[0], *placed]
                              for own in names if ":" in name and _starts(name, own)))


SESSION_FLAGS = ("--plugin-dir", "--plugin-dir-no-mcp")
# The flags whose plugin no plugin sent over a stream-json input replaces, before the prompt or mid-turn, by either
# request (measured on 2.1.351 and 2.1.352). One sent so replaced an installed plugin and a --plugin-dir-no-mcp one.
# CLAUDE_CODE_PLUGIN_DIRS is unmeasured.
STREAM_HELD = ("--plugin-dir",)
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
# Under any limit these refusals hold, so only none for both lets the call run.
NO_LIMIT = "set max_tier and min_tier to none in /config"
# A resumed session lists no skill the session listed before, so only a new one ends what counts from the start.
NEW_SESSION = "start a new Claude Code session, not a resumed one"
# These checks count from when the Claude Code process started, so a /clear doesn't end them.
RESTART = f"Ask the user to {NEW_SESSION}, or to {NO_LIMIT}."
RENEW = f" and then {NEW_SESSION}, since Claude Code keeps any copy it loaded"
# With no limit only the `paths` rule reads the listing, so otherwise a resumed session in a new process runs what it loads.
RESTART_ANY = "restart Claude Code, with a new session or this one resumed"
RENEW_ANY = f" and then {RESTART_ANY}, since Claude Code keeps any copy it loaded"
RENEW_WAIT = " and then try again in a few seconds, once Claude Code has read the change"
LET_MOD = "let Model Router's mod run (an organization's allowManagedModsOnly stops it)"


def _plugin_style(name: str) -> bool:
    """Whether a skill name may be a plugin's: a colon after a first part that is no folder path."""
    first, colon, _ = name.partition(":")
    return bool(colon and first and "/" not in first)


def _unrecorded(project: Path) -> tuple[list[tuple[Path, list[str]]], set[str]]:
    """The plugins Claude Code loads with no install record, each with the name it goes by, and why some may be unread:
    the keys of UNREAD_PLUGINS, and "unsure", "stdin" or "gone" for those only the mod can hold."""
    return _plugin_sources(project)[:2]


def _unread(why: set[str], name: str, project: Path) -> set[str]:
    """`_unrecorded`'s reasons `why`, but "stdin" only where a plugin sent over the input may hold `name`: not a
    `plugin:skill` name of a plugin a STREAM_HELD flag loads."""
    return why - {"stdin"} if "stdin" in why and _stream_held(name, project) else why


def _stream_held(name: str, project: Path) -> bool:
    """Whether `name` is `plugin:skill`, with one colon, of a plugin a STREAM_HELD flag loads, as its folder or one in
    it."""
    own, colon, rest = name.partition(":")
    if not colon or ":" in rest:
        return False
    plugins, _, _, held = _plugin_sources(project)
    return any(own in names for root, names in plugins if root in held or root.parent in held)


def _session_folders(project: Path) -> list[Path]:
    """The folders this session loads plugins from with no install record: each it names, and the synced ones."""
    return _plugin_sources(project)[2]


def _plugin_sources(project: Path) -> tuple[list[tuple[Path, list[str]]], set[str], list[Path], set[Path]]:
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


def _find_unrecorded(project: Path) -> tuple[list[tuple[Path, list[str]]], set[str], list[Path], set[Path]]:
    """Measured on Claude Code 2.1.351: `--plugin-dir` and `--plugin-dir-no-mcp` take one folder each, a relative one
    read from where the session started, and `CLAUDE_CODE_PLUGIN_DIRS` lists folders as the platform lists paths, absolute
    or starting with `~`, skipping the rest. A path is read as Node resolves it, `..` and all, and links keep their names.
    A folder that is no plugin loads each folder in it with a manifest, and a plugin goes by its manifest's name, else its
    folder's. A plugin with a manifest in the user's skills folder loads too. Unmeasured, since it needs a claude.ai
    account, the plugins synced into `plugins/synced/<account>/` are searched as well. A stream-json input can add more
    with a `reload_plugins` or `initialize` request, which the router can't see, though none replaced a plugin of its
    name from a STREAM_HELD flag's folder, the last value returned."""
    argv, parsed, sure = _launch()
    why = {"unsure"} if argv and not sure else set()
    why |= {"stdin"} if _over_input()[0] else set()
    if any(option == "--plugin-url" for option, _ in parsed) or not sure and launch.mentions(argv, "--plugin-url"):
        why.add("url")
    values = [(option, value) for option, value in parsed if option in SESSION_FLAGS] if sure else \
        [(flag, value) for flag in SESSION_FLAGS for value in launch.mentions(argv, flag)]
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or project)
    began = launch.started(os.environ.get("CLAUDE_PID"))
    named: list[Path] = []
    held: set[Path] = set()
    for option, value in ((option, value) for option, value in values if value and "\0" not in value):
        path = Path(value)
        if not path.is_absolute() and launch.moved(parsed):
            why.add("moved")
        path = Path(os.path.normpath(path if path.is_absolute() else start / path))
        # Gone since the start, so what Claude Code loaded from it can't be read.
        if sure and not os.path.exists(path) and _was_there(path, began):
            why.add("gone")
        named.append(path)
        if sure and option in STREAM_HELD:
            held.add(path)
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
    return _names(roots), why, folders, held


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
    that can't be read. Off Windows nothing sets the status change time back, so a link swapped in or a set time can't hide
    a change. Nor can a rename, except on HFS+, where only the folder's own time shows it."""
    try:
        own = os.lstat(path)
        # A plain entry gives stat the same answer; a link or a Windows junction leads on.
        stats = (own, os.stat(path)) if stat.S_ISLNK(own.st_mode) or getattr(own, "st_reparse_tag", 0) else (own,)
    except (OSError, ValueError):
        return None
    return max(launch.changed_by(info, not WRITE_TIMES) for info in stats)


def _since(paths: Iterable[Path], began: float, absent: bool = True) -> bool:
    """Whether any of `paths` changed at or after `began`; one that can't be read counts only with `absent`."""
    return any(absent if (when := _newest(path)) is None else when >= began and not _first_load(path, when) for path in paths)


def _first_load(path: Path | str, when: float) -> bool:
    """Whether an installed plugin's folder last changed, at `when`, as Claude Code made its `.in_use` folder there, which it
    does when a session first loads the plugin. With no birth time to read, that folder's last change stands for it."""
    if Path(path).parent.parent.parent != agents.plugins_folder() / "cache":
        return False
    try:
        info = os.lstat(os.path.join(path, ".in_use"))
    except (OSError, ValueError):
        return False
    made = getattr(info, "st_birthtime", 0) or info.st_ctime
    return stat.S_ISDIR(info.st_mode) and when <= made + 0.1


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
    return _since([path], since, absent=False)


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


def _new_at_start(path: Path | str, began: float) -> bool:
    """`_moved` as the session start asks it. On Windows, which keeps no status time, a time ahead of the clock counts as
    set before `began`."""
    when = _newest(path)
    return when is not None and when >= began and not (WRITE_TIMES and when > store.now() + AHEAD_SECONDS)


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
        elif step.parent not in (home / "skills" / "synced", home / "plugins" / "synced") and _since([step], since):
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
            return None, timed  # a nested folder: without the mod, only a name a nested skill can't take runs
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
                    if personal and entry.name in ("synced", ".trash"):
                        continue  # the synced skills have their own record, and a sync round moves old copies to .trash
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
        if folder in search.anchored:
            continue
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
        if str(path) in timed or path.parent in skip or path.parent.parent in skip or path in search.anchored \
                or path.parent.parent in search.anchored:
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
    import copy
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
    command Claude Code read at the start, or a bundled skill that is on, has exactly that name (measured on 2.1.351 and
    2.1.352)."""
    settled = _settled(name, project, True)
    reach = _plugin_style(name) or ":" not in name and not settled and not search.bundled
    why = _unread(_unrecorded(project)[1], name, project) | ({"skills"} if _project_plugins(project)[1] else set()) \
        if reach else set()
    unread = next((reason for reason in UNREAD_PLUGINS if reason in why), None)
    if unread:
        what, fix = UNREAD_PLUGINS[unread]
        return (f"the search for {skill} couldn't read every plugin this session loads ({what}), so the router can't tell "
                f"whether a skill of that name in a plugin it can't read forks a subagent onto a model outside the max_tier "
                f"or min_tier the user set, {MOD}, so {it} can't run. Ask the user to {fix}, or to {NO_LIMIT}.")
    return _unseen(name, skill, it, files, search, project, why, reach, settled)


def _shown(path: Path, project: Path) -> str:
    """`path` for a refusal, from the project folder where it is under it, else in full; a stand-in where it isn't plain."""
    return cfg.plain_path(path.relative_to(project) if project in path.parents else path) or "a skill file or folder"


def _restart(project: Path) -> str:
    """RESTART, or where the plugin can't keep a record of the start, what makes a new session help."""
    folder = store.data_dir()
    if os.access(folder, os.W_OK):
        return RESTART
    return (f"The plugin's data folder {_shown(folder, project)} can't be written, so it keeps no record of what this "
            f"session loaded, and a new session is refused too. Ask the user to make it writable and {NEW_SESSION}, or "
            f"to {NO_LIMIT}.")


def _unseen(name: str, skill: str, it: str, files: list[Path], search: _Search, project: Path, why: set[str],
            reach: bool, settled: bool) -> str:
    """Why the skill may run from a copy the router can't read, which only the mod can hold to the limits: the refusal,
    or "" when none applies."""
    began = launch.started(os.environ.get("CLAUDE_PID"))  # None where it can't be read
    # A file dropped for its size may have grown past it since Claude Code read it. A nested copy dates from its load.
    changed = None if began is None else next((step for path in dict.fromkeys([*files, *search.dropped])
                                               if path not in search.anchored
                                               and (step := _changed(path, _top(path, search), began))), None)
    if changed is not None and _held().get(str(changed), ()) is None:
        return (f"{_shown(changed, project)} was made after this session started, so Claude Code may not have read {skill} "
                f"there and may run another skill of that name, which the router can't read, {MOD}, so {it} can't run. "
                f"{_restart(project)}")
    if changed is not None:
        return (f"{_shown(changed, project)} changed after this session started, and Claude Code may still run the copy of "
                f"{skill} it read before, which the router can't read, {MOD}, so {it} can't run. {_restart(project)}")
    if "unsure" in why:
        return (f"this session's launch arguments can't be read for sure, as in a `--bg` session or one started with "
                f"`--args-from-env` on Windows, so the router can't tell which plugins they load or whether one replaces "
                f"{skill}, {MOD}, so {it} can't run. Ask the user to run it in a session started without --bg or "
                "--args-from-env, or with no max_tier or min_tier set in /config.")
    left = None if settled or began is None else _left(search, began, name)
    if left is not None:
        return (f"{_shown(left, project)} changed after this session started, and Claude Code may still run a copy of "
                f"{skill} it read before, from a skill since deleted, renamed or given another name there, which the "
                f"router can't read, {MOD}, so {it} can't run. {_restart(project)}")
    if ":" not in name and _over_input()[1] and not _settled(name, project, False):
        return (f"this session can add folders over its input (--initialize-fields names additionalDirectories), which "
                f"the router can't read, and no project or personal skill folder named {it} that Claude Code read at the "
                f"start holds the name, {MOD}, so {it} can't run. Ask the user to {LET_MOD}, or to {NO_LIMIT}.")
    if "stdin" in why and not _settled(name, project, False, added=True):
        return (f"this session reads its input as stream-json, as the Agent SDK and the IDE extensions do, and a plugin "
                f"sent over that input may hold {skill}, which the router can't read, {MOD}, so {it} can't run. Ask the "
                f"user to {LET_MOD}, or to {NO_LIMIT}.")
    if "gone" in why:
        return (f"a folder this session loaded plugins from at its start, by --plugin-dir or CLAUDE_CODE_PLUGIN_DIRS, is "
                f"gone, so the router can't read the plugin "
                f"Claude Code loaded from it, which may hold {skill}, {MOD}, so {it} can't run. {RESTART}")
    if reach and began is not None and _plugins_moved(name, search, project, began):
        return (f"a plugin folder {skill} may come from changed after this session started, and Claude Code runs what it "
                f"held then until the plugins reload, which the router can't read, {MOD}, so {it} can't run. {_restart(project)}")
    return _strict(search.strict, skill, it, search.doubt, project, name, search.unloaded, search.resumed) \
        if search.strict else ""


def _strict(why: str, skill: str, it: str, doubt: tuple[Path, str] | None = None, project: Path | None = None,
            name: str = "", unloaded: tuple | None = None, resumed: bool = False) -> str:
    """The refusal of a name a nested skill may take, under a limit without the mod. Claude Code keeps running a nested
    or /cd-loaded copy after its folder changes or goes (measured on 2.1.351 and 2.1.352), so only a source that runs over
    every such copy, or a transcript that dates the copy it loaded, lets the name run. `doubt` is a file that would, and
    why Claude Code may not offer it; `unloaded`, why the transcript can't date the copy, where that can be said."""
    if unloaded is not None and doubt is None:
        rel = cfg.plain_path(PurePosixPath(unloaded[-1])) or "a nested folder"
        if unloaded[0] == "changed":
            return (f"Claude Code loaded {skill} from {rel}/.claude/skills, and {_shown(unloaded[1], project or Path())} "
                    f"changed after that, so Claude Code may still run the copy it loaded, which the router can't read, "
                    f"{MOD}, so {it} can't run. Ask the user to {NEW_SESSION}, which drops the copies it loaded, or to "
                    f"{LET_MOD}, or to {NO_LIMIT}.")
        return (f"Claude Code loaded {skill} from {rel}/.claude/skills with no load record the router can read, as after "
                f"a /cd into that folder, a /resume, or a load by an agent still running, so the router can't tell "
                f"whether the file there now is the copy it loaded, {MOD}, so {it} can't run. Ask the user to start "
                f"Claude Code in {rel}, or to {LET_MOD}, or to {NO_LIMIT}.")
    if doubt is not None and doubt[1] == "market":
        return (f"the local marketplace of {skill} may have changed its folder or its marketplace.json since Claude Code "
                f"started, so Claude Code may still run an older copy of the plugin, which the router can't read, {MOD}, so "
                f"{it} can't run. Ask the user to "
                f"{NEW_SESSION + ', or to ' if launch.started(os.environ.get('CLAUDE_PID')) is not None else ''}{LET_MOD}, or to "
                f"{NO_LIMIT}.")
    holder = "a project, personal or --add-dir skill folder or command, or a bundled skill every session offers"
    if doubt is not None and why != "named":
        shown = _shown(doubt[0], project) if project is not None else "a skill file"
        reason = f"{_shown(doubt[1].folder, project) if project is not None else 'a skills or commands folder'}, which " \
            "Claude Code read at the start, changed since" if isinstance(doubt[1], _Changed) else DOUBTS[doubt[1]]
        where = (f"{shown} would hold {it} over a skill in a nested folder, but {reason}, so Claude Code may run "
                 f"{skill} from a skill in a nested folder or in a folder a /cd passed")
    elif why == "nested" and name in BUNDLED:
        where = (f"Claude Code's bundled {it} runs over a nested skill only while bundled skills are on, and a setting, "
                 f"launch argument or managed source the router can't read may turn them off, so Claude Code may run "
                 f"{skill} from a skill in a nested folder or in a folder a /cd passed")
    elif why == "nested" and name in GATED:
        where = (f"Claude Code offers its bundled {it} only where a setting, a feature or the account turns it on, which "
                 f"the router can't tell, so Claude Code may run {skill} from a skill in a nested folder or in a folder a "
                 "/cd passed")
    else:
        where = {"nested": f"no file that Claude Code surely runs for {it} over a nested skill was found ({holder}), so "
                           f"Claude Code may run {skill} from a skill in a nested folder or in a folder a /cd passed",
                 "named": f"a skill in a nested folder can give {it} as its `name`, since only a space or nothing follows "
                          f"a colon in it, so Claude Code may run {skill} from one",
                 "qualified": f"Claude Code calls a skill in a nested folder `folder:skill`, and no plugin it surely loaded or "
                              f"project, personal or --add-dir command holds {it}, so Claude Code may run {skill} from one"}[why]
    if resumed:
        return (f"{where}, or from a copy it loaded there that changed or went since, which the router can't check, "
                f"{MOD}, so {it} can't run. This session was resumed, and a resumed session lists no skill again that "
                f"its earlier run listed, which the router reads to let this name run. Ask the user to {NEW_SESSION}, "
                f"or to {LET_MOD}, or to {NO_LIMIT}.")
    return (f"{where}, or from a copy it loaded there that changed or went since, which the router can't check, {MOD}, so "
            f"{it} can't run. Ask the user to {LET_MOD}, or to {NO_LIMIT}"
            f"{', or to ' + NEW_SESSION if doubt is not None and doubt[1] == 'changed' else ''}.")


def _relative(text: str) -> bool:
    """Whether `text` is a folder below the start folder as a listing names one: plain segments joined by `/`."""
    return bool(text) and ":" not in text and "\n" not in text and all(map(_safe, text.split("/")))


class _Log:
    """The session's transcript from this Claude Code process's start, and its subagents' read on demand, each searched
    for its listing and load rows only, as far as LOAD_BYTES in all holds every row the process wrote. Rows of an
    earlier process, as a resumed session keeps, count for nothing. What a search found is kept for the process's
    next hook, which searches only what was written since."""

    def __init__(self, path: str, began: float, main: transcript.Marked, left: int, kept: dict, key: str,
                 was: dict) -> None:
        self.path, self.began, self.main, self.left = path, began, main, left
        self.kept, self.key, self.was = kept, key, was  # what each file's search found, and what the last hook kept
        self._subagents: list[transcript.Marked] | None = None
        self._looked = False
        self.resumed = False  # a listing row of an earlier process named the skill, as in a resumed session

    def subagents(self) -> list[transcript.Marked] | None:
        """Each subagent transcript written since the start, a Workflow's agents' included, or None where they can't
        all be read."""
        if not self._looked:
            self._looked, self._subagents = True, self._read()
            _keep_marks(self)
        return self._subagents

    def _read(self) -> list[transcript.Marked] | None:
        folder = os.path.join(os.path.splitext(self.path)[0], "subagents")
        paths: list[str] = []
        try:
            for inner in (folder, *_workflows(folder)):
                with os.scandir(inner) as listing:
                    # One last written before the start holds no row of this process; the file times may be coarse.
                    paths += [entry.path for entry in listing if entry.name.startswith("agent-")
                              and entry.name.endswith(".jsonl") and entry.stat().st_mtime >= self.began - LOAD_MARGIN]
                if len(paths) > LOAD_FILES:
                    return None
        except FileNotFoundError:
            if not paths:
                return []
            return None
        except (OSError, ValueError):
            return None
        found = []
        for path in sorted(paths):
            got = transcript.marked(path, self.began, self.left, self.kept.setdefault(path, {}))
            if got is None:
                return None
            found.append(got)
            self.left -= got.size - got.low
        return found


def _workflows(folder: str) -> list[str]:
    """The folder of each Workflow run in a session's subagents folder, which holds its agents' transcripts."""
    try:
        with os.scandir(os.path.join(folder, "workflows")) as listing:
            return sorted(entry.path for entry in itertools.islice(listing, LOAD_FILES + 1) if entry.is_dir())
    except FileNotFoundError:
        return []


MARKS_FILE = "transcript-marks"


def _keep_marks(log: _Log) -> None:
    """Keeps what the search found in each file for the process's next hook, unless no file changed."""
    if log.kept != log.was:
        store.update_part(MARKS_FILE, log.key, lambda entry: (entry.clear(), entry.update(
            path=log.path, files=log.kept, started=log.began)), _gone)
        import copy
        log.was = copy.deepcopy(log.kept)


def _log(path: object, began: float | None) -> _Log | None:
    """The session's transcript at `path` from the process start `began`, read once in a hook run; None where it can't
    be read within LOAD_BYTES, or the start isn't known."""
    if began is None or not isinstance(path, str) or not path or "\0" in path:
        return None

    def read() -> _Log | None:
        # A part per process and transcript, named by a digest of its path, which the part keeps to tell two apart.
        key = f"{os.environ.get('CLAUDE_PID')}-{store.sha256(path.encode('utf-8', 'surrogatepass'))[:32]}"
        entry = store.load_part(MARKS_FILE, key)
        files = entry.get("files") if agents._same_start(entry, began) and entry.get("path") == path else None
        kept = {name: dict(entry) for name, entry in files.items() if isinstance(entry, dict)} \
            if isinstance(files, dict) else {}
        import copy
        was = copy.deepcopy(kept)
        got = transcript.marked(path, began, LOAD_BYTES, kept.setdefault(path, {}))
        if got is None:
            return None
        log = _Log(path, began, got, LOAD_BYTES - (got.size - got.low), kept, key, was)
        _keep_marks(log)
        return log
    return cfg._kept(("load log", path, began), read)


def _listings(log: _Log, leaf: str, earlier: bool = False) -> Iterable[tuple[int, float, dict | None, list[str]]]:
    """Each skill listing row of this process in the main transcript whose names hold `leaf` or end in `:leaf`, last
    first: where it starts, its time, its line for each name (None where its shape isn't read here), and its names.
    With `earlier`, the rows of the processes before it instead."""
    rows = log.main.rows("listing")
    _keep_marks(log)
    for at in reversed(rows):
        line = log.main.line(at)
        if '"skill_listing"' not in line or leaf not in line:
            continue
        found = transcript.stamped(line)
        listing = found[0].get("attachment") if found else None
        if not isinstance(listing, dict) or listing.get("type") != "skill_listing" \
                or found[0].get("type") != "attachment" or found[0].get("isSidechain") is True:
            continue
        names = listing.get("names")
        names = [name for name in names if isinstance(name, str)] if isinstance(names, list) else []
        if names and not any(name == leaf or name.endswith(f":{leaf}") for name in names):
            continue
        if found[1] < log.began:
            log.resumed = True
            if not earlier:
                continue
        elif earlier:
            continue
        yield at, found[1], transcript.listing_entries(listing), names


def _latest_listing(log: _Log, leaf: str, earlier: bool = False) -> dict | None:
    """The lines of this process's last listing row that names `leaf`, or a nested `folder:leaf`; None where there is
    none, or where its lines can't be read. With `earlier`, of the processes before it."""
    for _, _, entries, names in _listings(log, leaf, earlier):
        if entries is None:
            return None
        if leaf in entries or any(_unknown_or_nested(text, leaf) for key, text in entries.items() if key.endswith(f":{leaf}")):
            return entries
    return None


def _bare_line(log: _Log, leaf: str, earlier: bool = False) -> str | None:
    """The bare name's line in this process's last listing row in the main transcript that has one, where no later row
    lists a `folder:leaf` that may hold the name: a nested copy's `from` line, or a line cut short. A `scoped to` line
    names the bare name as held, so it passes, as a plugin's line does. With `earlier`, of the processes before it."""
    for _, _, entries, _ in _listings(log, leaf, earlier):
        if entries is None:
            return None
        if leaf in entries:
            return entries[leaf]
        if any(key.endswith(f":{leaf}") and _may_hold(text, leaf) for key, text in entries.items()):
            return None
    return None


def _may_hold(text: str | None, leaf: str) -> bool:
    own = transcript.nested(text, leaf)
    return text is None or text.endswith("\u2026") or own is not None and own[1] == "from"


def _unknown_or_nested(text: str | None, leaf: str) -> bool:
    """Whether a listing line may be a nested copy's: one with a nested suffix, or a name with no line read here."""
    return text is None or transcript.nested(text, leaf) is not None


def _holder(entries: dict, leaf: str, rel: str | None) -> str | None:
    """The folder whose nested copy a listing row's lines give the name: for a bare name, the one its line names, with
    no nested `folder:leaf` beside it; for `rel:leaf`, `rel` where its own line or the bare name's names it."""
    if rel is None:
        own = transcript.nested(entries.get(leaf), leaf)
        if own is None or own[1] != "from" or not _relative(own[0]):
            return None
        return None if any(_unknown_or_nested(text, leaf) for key, text in entries.items() if key.endswith(f":{leaf}")) \
            else own[0]
    for key in (f"{rel}:{leaf}", leaf):
        if key in entries:
            own = transcript.nested(entries[key], leaf)
            return rel if own is not None and own[0] == rel and (key != leaf or own[1] == "from") else None
    return None


def _load_row(log: _Log, leaf: str, rel: str, folder: Path) -> tuple[transcript.Marked, int, float] | str | None:
    """The first row of this process, in the main transcript or a subagent's, that records Claude Code loading `leaf`
    from `rel`: its transcript, where it starts and its time. "" where there is none; None where such a row has another
    shape or names a skills folder other than `folder`, or a transcript can't be read."""
    subagents = log.subagents()
    if subagents is None:
        return None
    shown, first = f"{rel}/.claude/skills", None
    searched = [(marked, marked.rows("load")) for marked in (log.main, *subagents)]
    _keep_marks(log)
    for marked, rows in searched:
        for at in rows:
            line = marked.line(at)
            found = transcript.stamped(line) if '"dynamic_skill"' in line else None
            load = found[0].get("attachment") if found else None
            if not isinstance(load, dict) or load.get("type") != "dynamic_skill" or found[1] < log.began \
                    or load.get("displayPath") != shown:
                continue
            names, given = load.get("skillNames"), load.get("skillDir")
            if not isinstance(names, list) or not isinstance(given, str):
                return None
            if leaf not in names and f"{rel}:{leaf}" not in names:
                continue
            if not os.path.isabs(given) or Path(given) != folder:
                return None
            if first is None or found[1] < first[2]:
                first = (marked, at, found[1])
    return first or ""


def _listed_before(log: _Log, leaf: str, rel: str, load: tuple[transcript.Marked, int, float]) -> bool:
    """Whether a listing row of this process in the main transcript names the copy from `rel` before its load row, as
    after a /cd, which loads a folder and writes no load row."""
    marked, place, when = load
    for at, written, entries, names in _listings(log, leaf):
        if not (written < when or marked is log.main and at < place):
            continue
        if entries is None:
            if not names or leaf in names or f"{rel}:{leaf}" in names:
                return True
        elif any(key in entries and (entries[key] is None or (own := transcript.nested(entries[key], leaf)) is not None
                                     and own[0] == rel) for key in (leaf, f"{rel}:{leaf}")):
            return True
    return False


def _unmoved(path: Path, start: Path, before: float) -> tuple[str, Path] | None:
    """None where the skill file and each folder from its own up to the start folder are as they were at `before`, else
    why not: "changed" and what changed or went, or "odd" and a link or another kind of entry."""
    try:
        own = os.lstat(path)
    except FileNotFoundError:
        return "changed", path
    except (OSError, ValueError):
        return "odd", path
    if not stat.S_ISREG(own.st_mode):
        return "odd", path
    late = functools.partial(_after, before)
    if any(map(late, launch.change_times(own))):
        return "changed", path
    folder, walked = path.parent, []
    while True:
        try:
            info = os.lstat(folder)
        except FileNotFoundError:
            return "changed", folder
        except (OSError, ValueError):
            return "odd", folder
        if not stat.S_ISDIR(info.st_mode):
            return "odd", folder
        walked.append((folder, info))
        # A rename sets the status time of what it moves and the write time of the folder it lands in, so a folder
        # swapped in shows in both; so does a write in it and one beside it, which a record of what it is tells apart.
        if late(info.st_ctime_ns) and _written_since(folder.parent, before) \
                and not any(_proven(step, seen, start, late) for step, seen in walked):
            return "changed", folder
        if folder == start:
            remember_chains([(path.parent, start)])
            return None
        if folder == folder.parent:
            return "odd", folder
        folder = folder.parent


def _after(before: float, ns: int) -> bool:
    return ns / 1e9 >= before


def _entries_moved(info: os.stat_result) -> int:
    """When something was last made, moved or removed in a folder, in nanoseconds; never a time set ahead of that."""
    return launch.change_times(info, not WRITE_TIMES)[0]


def _written_since(folder: Path, before: float) -> bool:
    try:
        return _entries_moved(os.lstat(folder)) / 1e9 >= before
    except (OSError, ValueError):
        return True


RECORDS_FILE = "folder-records"
KEPT_RECORDS = 64  # records of folders one Claude Code process keeps: the first quarter and the latest
RECORDS_BYTES = 1 << 20  # past this a process's file drops records too, from the middle as KEPT_RECORDS does
START_FOLDERS = 500  # folders directly in the start folder a session start records
HOLDER_LOOKS = 2000  # folders a session start looks in for a skills folder one or two levels below the start folder
HOLDER_LISTS = 100  # of the folders in the start folder, those it lists for the second level, as opening one costs most


def _records() -> list[dict]:
    """This process's records of what folders were, oldest first: each maps a folder to its device, file number,
    status change time and its parent's write time when the record was taken."""
    pid = os.environ.get("CLAUDE_PID")

    def read() -> list[dict]:
        entry = store.load_part(RECORDS_FILE, pid)
        return _decoded(entry) if agents._same_start(entry, launch.started(pid)) else []
    return cfg._kept(("folder records", pid), read)


class _Folders:
    """One record's folders, as a mapping from each path to its [device, file number, status change time, parent's write
    time], looked up in the rows the file's records share."""
    __slots__ = ("rows", "ids", "above", "own")

    def __init__(self, rows: dict[str, list[list]], ids: set[int], above: dict[str, int], own: dict[int, int]):
        self.rows, self.ids, self.above, self.own = rows, ids, above, own

    def get(self, path: str, default: object = None) -> object:
        for at, dev, ino, ctime in self.rows.get(path, ()):
            if at in self.ids:
                return [dev, ino, ctime, self.own.get(at, self.above.get(os.path.dirname(path)))]
        return default

    def __getitem__(self, path: str) -> list:
        found = self.get(path)
        if found is None:
            raise KeyError(path)
        return found


def _row(row: object) -> bool:
    return isinstance(row, list) and len(row) == 4 and isinstance(row[0], str) and all(type(n) is int for n in row[1:])


def _pairs(value: object, first: type) -> list:
    return [pair for pair in value if isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], first)
            and type(pair[1]) is int] if isinstance(value, list) else []


def _decoded(entry: dict) -> list[dict]:
    """The records a process's file keeps: a row per distinct [path, device, file number, status change time], and per
    record the rows it holds (`ids`), each parent's write time (`above`) and a row's own where it differs (`own`)."""
    rows: dict[str, list[list]] = {}
    raw = entry.get("rows")
    for at, row in enumerate(raw if isinstance(raw, list) else ()):
        if _row(row):
            rows.setdefault(row[0], []).append([at, *row[1:]])
    kept = entry.get("records")
    return [{"at": record.get("at"), "folders": _Folders(rows, {n for n in ids if type(n) is int},
                                                          dict(_pairs(record.get("above"), str)),
                                                          dict(_pairs(record.get("own"), int)))}
            for record in (kept if isinstance(kept, list) else ())
            if isinstance(record, dict) and isinstance(ids := record.get("ids"), list)]


def _encoded(rows: list[list], records: list[dict]) -> dict:
    """`rows` and `records` as `_decoded` reads them, with the rows no record holds dropped and the rest renumbered."""
    used = sorted({n for record in records for n in record["ids"]})
    number = {old: new for new, old in enumerate(used)}
    return {"rows": [rows[n] for n in used],
            "records": [{**record, "ids": [number[n] for n in record["ids"]],
                         "own": [[number[n], time] for n, time in record["own"] if n in number]} for record in records]}


def _snapshot(chains: Iterable[tuple[Path | str, Path | str | None]]) -> dict[str, list]:
    """What each folder on each chain is now, from the folder up to its top (the root where None). A chain with a link or an
    unreadable folder on it is left out from there down, so each folder kept has its whole way up kept too."""
    steps: dict[str, str] = {}  # each folder and the one above it
    walked: dict[str, set[str]] = {}
    for folder, top in chains:
        step, end = str(folder), str(top)
        done = walked.setdefault(end, set())
        while step not in done:
            done.add(step)
            up = steps[step] = os.path.dirname(step)
            if step in (end, up):
                break
            step = up
    found, moved, above = {}, {}, set(steps.values())
    # A folder is read after each one in it: a rename between the two then shows in its write time.
    for step in sorted(above.union(steps), key=len, reverse=True):
        try:
            info = found[step] = os.lstat(step)
        except (OSError, ValueError):
            continue
        if step in above:
            moved[step] = _entries_moved(info)
    taken: dict[str, list] = {}
    for step in reversed(found):
        info, up = found[step], steps.get(step)
        if up in moved and stat.S_ISDIR(info.st_mode) and (step in walked or up == step or up in taken):
            taken[step] = [info.st_dev, info.st_ino, info.st_ctime_ns, moved[up]]
    return taken


def remember_chains(chains: Iterable[tuple[Path | str, Path | str | None]]) -> None:
    """Keeps for this process what each folder on each chain is now, where a record doesn't hold it yet: a later check
    can then tell a folder that was only written in from one renamed into its place."""
    pid = os.environ.get("CLAUDE_PID") if LOAD_RECORDS else None
    began = launch.started(pid) if pid else None
    taken = _snapshot(chains) if began is not None else {}
    known = _records() if taken else []
    if not taken or all(any(record["folders"].get(path, [None, None])[:2] == entry[:2] for record in known)
                        for path, entry in taken.items()):
        return

    def change(entry: dict) -> None:
        # The start is kept inside, as Linux reads a process's start a few hundredths apart each time.
        same = agents._same_start(entry, began)
        rows, kept = (entry.get("rows"), entry.get("records")) if same else ([], [])
        rows = list(rows) if isinstance(rows, list) else []
        kept = [{"at": r.get("at"), "ids": [n for n in r["ids"] if type(n) is int and 0 <= n < len(rows)],
                 "above": _pairs(r.get("above"), str), "own": _pairs(r.get("own"), int)}
                for r in (kept if isinstance(kept, list) else ()) if isinstance(r, dict) and isinstance(r.get("ids"), list)]
        number = {tuple(row): n for n, row in enumerate(rows) if _row(row)}
        above: dict[str, int] = {}
        ids, own = [], []
        for path, (dev, ino, ctime, written) in taken.items():
            at = number.setdefault((path, dev, ino, ctime), len(rows))
            if at == len(rows):
                rows.append([path, dev, ino, ctime])
            ids.append(at)
            if above.setdefault(os.path.dirname(path), written) != written:
                own.append([at, written])
        kept.append({"at": store.now(), "ids": ids, "above": [[parent, time] for parent, time in above.items()], "own": own})
        if len(kept) > KEPT_RECORDS:
            del kept[KEPT_RECORDS // 4:len(kept) - KEPT_RECORDS * 3 // 4]
        packed = _encoded(rows, kept)
        while len(packed["records"]) > 1 and len(json.dumps(packed, separators=(",", ":"))) > RECORDS_BYTES:
            del kept[min(KEPT_RECORDS // 4, len(kept) - 2)]
            packed = _encoded(rows, kept)
        entry.clear()
        entry.update(started=began, **packed)
    try:
        store.update_part(RECORDS_FILE, pid, change, _gone)
    except OSError:
        pass
    (cfg.memo or {}).pop(("folder records", pid), None)


def _proven(folder: Path, own: os.stat_result, top: Path | None, late: Callable[[int], bool],
            anchors: set | frozenset = frozenset()) -> bool:
    """Whether a record shows `folder`, which is `own` now, to be the folder it was when `late` starts to count: one
    taken where no folder from it up to `top` (the root where None), or to a folder of `anchors`, shows a rename since
    then, or where the first that does is shown so in turn."""
    memo: dict[tuple, bool] = {}
    end = None if top is None else str(top)

    def proven(path: str, identity: list) -> bool:
        if (path, *identity) in memo:
            return memo[(path, *identity)]
        memo[(path, *identity)] = False
        for record in _records():
            folders, step = record["folders"], path
            if not _entry(folders.get(path)) or folders[path][:2] != identity:
                continue
            while _entry(folders.get(step)):
                if step != path and tuple(folders[step][:2]) in anchors:
                    memo[(path, *identity)] = True
                    return True
                ctime, written = folders[step][2:4]
                if late(ctime) and late(written):
                    if step != path and proven(step, folders[step][:2]):
                        memo[(path, *identity)] = True
                        return True
                    break
                if step == end or os.path.dirname(step) == step:
                    memo[(path, *identity)] = True
                    return True
                step = os.path.dirname(step)
        return False
    return proven(str(folder), [own.st_dev, own.st_ino])


def _entry(value: object) -> bool:
    return isinstance(value, list) and len(value) == 4 and all(isinstance(n, int) for n in value)


def remember_start(project: Path) -> None:
    """At a session start: what the start folder and up to START_FOLDERS folders in it are, the folders on the way to
    each skills folder one or two levels below it, and those on the way to each start skill or command reached through a
    link, so ordinary writes in them later aren't read as a folder swapped in."""
    start = str(_start(project))
    chains: list[tuple[str, str | None]] = [(start, start)]
    try:
        with os.scandir(start) as listing:
            tops = [entry.path for entry in itertools.islice(listing, SCAN_ENTRIES) if entry.is_dir(follow_symlinks=False)]
    except (OSError, ValueError):
        tops = []
    chains += [(top, start) for top in tops[:START_FOLDERS]]
    # A nested copy off a local disk is never lifted, so its folders need no record.
    chains += [(folder, start) for folder in _shallow_skills(tops)] if tops and _disk(start) in LOCAL_DISKS else []
    if LINKS_FOLLOWED:
        for root, kind in _start_roots(project, 3):
            for _, file, via in _entries(root, kind)[0]:
                walked = _walk_links(file) if via else None
                if walked is not None:
                    chains += [(os.path.dirname(entry), None) for entry in (*walked[1], walked[0])]
    remember_chains(chains)


def _shallow_skills(tops: list[str]) -> list[str]:
    """The .claude/skills folders in each of `tops` and in each folder directly in the first HOLDER_LISTS, looking in
    HOLDER_LOOKS folders at most. Hidden folders and node_modules are passed over."""
    def plain(name: str) -> bool:
        return not name.startswith(".") and name != "node_modules"
    looked = [top for top in tops if plain(os.path.basename(top))]
    for top in looked[:HOLDER_LISTS]:
        try:
            with os.scandir(top) as listing:
                looked += [entry.path for entry in itertools.islice(listing, HOLDER_LOOKS)
                           if plain(entry.name) and entry.is_dir(follow_symlinks=False)]
        except (OSError, ValueError):
            pass
    return [skills for folder in looked[:HOLDER_LOOKS] if os.access(skills := f"{folder}/.claude/skills", os.F_OK)]


def remember_edit(project: Path, file: object) -> None:
    """After an Edit or Write below the start folder: what each nested skills folder above the file and the folders on
    its way up to the start folder are."""
    start = _start(project)
    if not isinstance(file, str) or not os.path.isabs(file) or "\0" in file:
        return
    path = Path(file)
    if start not in path.parents:
        return
    chains = [(folder / ".claude" / "skills", start) for folder in path.parents
              if start in folder.parents and os.path.isdir(folder / ".claude" / "skills")]
    remember_chains(chains)


_ESCAPED = agents._Lazy(r"\\([0-7]{3})")


def _mount_type(table: str, path: str) -> str | None:
    """The kind of the deepest mount in a /proc/self/mountinfo table that holds `path`."""
    best, kind = -1, None
    for line in table.splitlines():
        left, mark, right = line.partition(" - ")
        fields, after = left.split(" "), right.split(" ")
        if not mark or len(fields) < 5 or not after[0]:
            continue
        point = _ESCAPED.sub(lambda code: chr(int(code.group(1), 8)), fields[4])
        if (path == point or path.startswith(point.rstrip("/") + "/")) and len(point) >= best:
            best, kind = len(point), after[0]
    return kind


def _disk(path: str) -> str | None:
    """The kind of file system `path` is on, as the system names it, or None where it can't be read."""
    try:
        if sys.platform == "darwin":
            import ctypes
            libc = ctypes.CDLL(None, use_errno=True)
            call = getattr(libc, "statfs$INODE64" if os.uname().machine == "x86_64" else "statfs")
            call.argtypes, call.restype = [ctypes.c_char_p, ctypes.c_void_p], ctypes.c_int
            found = ctypes.create_string_buffer(4096)  # a 64-bit struct statfs, which is 2168 bytes
            if call(os.fsencode(path), found) != 0:
                return None
            return found.raw[72:88].split(b"\0", 1)[0].decode("ascii", "replace")  # f_fstypename
        if sys.platform.startswith("linux"):
            with open("/proc/self/mountinfo", "rb") as fh:
                return _mount_type(fh.read(1 << 22).decode("utf-8", "replace"), os.path.realpath(path))
    except (OSError, ValueError, AttributeError, ImportError):
        return None
    return None


def _nested_copy(name: str, files: list[Found], search: _Search, log_path: object, snap: settings.Snapshot) -> list[Found]:
    """`files` with the nested copy of the skill the session's transcript dates, and the strict rule lifted for it: Claude
    Code keeps the first copy it loads from a nested folder for the whole process (measured on 2.1.351 and 2.1.352), so
    a file unchanged since that load is the copy it runs. Only for a bare name no start copy holds, or `folder:name`, and
    only where each step holds; else `files` as given, and `search.unloaded` where the refusal can say why."""
    project = snap.project
    *prefix, leaf = name.split(":")
    rel = prefix[0] if prefix else None
    if (not LOAD_RECORDS or search.doubt is not None or leaf in BUNDLED or leaf in GATED or len(prefix) > 1
            or (search.strict == "qualified") != (rel is not None) or rel is not None and not _relative(rel)):
        return files
    start = _start(project)
    if any(source != "plugin" and not (rel and start / rel / ".claude" / "skills" in path.parents)
           for path, source in files):
        return files  # a start copy the lookup found
    log = _log(log_path, launch.started(os.environ.get("CLAUDE_PID")))
    entries = _latest_listing(log, leaf) if log is not None else None
    # A new session helps only where the earlier run's own listing let the name through.
    before = _latest_listing(log, leaf, True) if log is not None and log.resumed else None
    search.resumed = before is not None and _holder(before, leaf, rel) is not None
    held = _holder(entries, leaf, rel) if entries is not None else None
    if held is None:
        return files
    if rel is not None:
        others, cut, bare = _files(leaf, project, True, None, True, False, snap.read)
        if cut or bare.doubt is not None or any(source != "plugin" for _, source in others):
            return files
    path = _loaded_copy(log, leaf, held, start, search)
    if path is None:
        return files
    search.strict, search.anchored = "", {path, path.parent.parent}
    return files if any(found == path for found, _ in files) else [*files, (path, "project")]


def _loaded_copy(log: _Log, leaf: str, held: str, start: Path, search: _Search) -> Path | None:
    """The file of the nested copy in the package `held` that Claude Code surely loaded and still runs, or None, with
    `search.unloaded` where the refusal can say why."""
    folder = start / held / ".claude" / "skills"
    load = _load_row(log, leaf, held, folder)
    if load is None:
        return None
    if load == "" or _listed_before(log, leaf, held, load):
        search.unloaded = ("cd", held)
        return None
    path = folder / leaf / "SKILL.md"
    before = _load_start(load, path)
    why = _unmoved(path, start, before) if before is not None else ("odd", path)
    if why is not None:
        search.unloaded = ("changed", why[1], held) if why[0] == "changed" else None
        return None
    if _disk(str(folder)) not in LOCAL_DISKS or not _exact(folder, leaf) or not _exact(path.parent, "SKILL.md") \
            or not _fits(path, SKILL_BYTES):
        return None
    info = _read(path)
    return path if info["name_sure"] and info["name"] in (None, leaf) else None


def _one_package(name: str, files: list[Found], search: _Search, project: Path, log_path: object) -> list[Found]:
    """`files` without the nested copies Claude Code doesn't run for a bare name more than one package gives: the last
    listing gives the name to one package, whose copy the transcript dates. With a start copy of the name, `files`."""
    nested = {path for path, source in files if source == "project" and _nested_rel(path, project, False) is not None}
    if len(nested) < 2 or not LOAD_RECORDS or ":" in name or name in BUNDLED or name in GATED or search.doubts \
            or any(source != "plugin" and path not in nested for path, source in files):
        return files
    log = _log(log_path, launch.started(os.environ.get("CLAUDE_PID")))
    entries = _latest_listing(log, name) if log is not None else None
    held = _holder(entries, name, None) if entries is not None else None
    path = _loaded_copy(log, name, held, _start(project), _Search()) if held is not None else None
    return [found for found in files if found[0] not in nested or found[0] == path] if path in nested else files


def _gated_listed(name: str, files: list[Found], search: _Search, log_path: object) -> None:
    """Lifts the strict rule for a gated bundled skill this process's listing gives its own line, with no start copy of
    the name: Claude Code then runs it inline over any nested copy, so no model needs holding."""
    if search.doubt is not None or any(source != "plugin" for _, source in files):
        return
    log = _log(log_path, launch.started(os.environ.get("CLAUDE_PID")))
    if log is not None and _bare_line(log, name) == GATED_LINES[name]:
        search.strict = ""
    search.resumed = log is not None and log.resumed and _bare_line(log, name, True) == GATED_LINES[name]


def _active_paths(leaf: str, search: _Search, project: Path, log_path: str | None, cache: dict | None,
                  limited: bool = True) -> bool:
    """Whether the one start skill held back only by its `paths` key holds the bare name all the same: this process's last
    listing row in the main transcript that names it gives its plain line and its `description`. Measured on 2.1.351
    and 2.1.352, an active `paths` skill ran over a nested copy, which the listing then named `folder:name`. Under a limit
    every other check on the file still runs, and it is read only where the nested copy it may leave the name to refuses
    it today. With no limit it is read for each bare call of the name, before the nested walk, and the listing row is the
    evidence: only the file's own checks run, so a start folder that changed since the start doesn't count. In a resumed
    session whose earlier run listed that line, a load row of this process that names a nested copy `folder:name` is the
    evidence instead."""
    if len(search.doubts) != 1 or search.doubts[0][3] != "paths" or not log_path \
            or leaf in BUNDLED and _bundled(leaf, project, cache):
        return False
    base, path, skill, _ = search.doubts[0]
    log = _log(log_path, launch.started(os.environ.get("CLAUDE_PID")))
    line = _bare_line(log, leaf) if log is not None else None
    search.resumed = log is not None and (log.resumed or not limited) and _bare_line(log, leaf, True) in (
        _listed_as(path, leaf) or (),)
    # A resumed process lists the copy no more, but names a nested copy loaded after the match `folder:name`.
    if line is None and (limited or not search.resumed or not _loaded_by_folder(log, leaf, _start(project))):
        return False
    if line is not None and line != _listed_as(path, leaf):
        # Any line but a nested copy's or Claude Code's own may be this copy's in a shape the router doesn't build.
        if transcript.nested(line, leaf) is None and line != GATED_LINES.get(leaf):
            search.doubt, search.doubts = (path, "listing"), [(base, path, skill, "listing")]
        return False
    doubt = _sure_source(base, path, leaf, skill, project, True) if limited else _offered(path, skill, True)
    search.doubt, search.doubts = ((path, doubt), search.doubts) if doubt else (None, [])
    return not doubt


def _loaded_by_folder(log: _Log, leaf: str, start: Path) -> bool:
    """Whether this process's load rows name a nested copy of `leaf` only as `folder:leaf`, and at least one does: Claude
    Code names it so where another copy holds the bare name as it loads (measured on 2.1.351 and 2.1.352)."""
    subagents = log.subagents()
    if subagents is None:
        return False
    searched, seen = [(marked, marked.rows("load")) for marked in (log.main, *subagents)], False
    _keep_marks(log)
    for marked, rows in searched:
        for at in rows:
            line = marked.line(at)
            found = transcript.stamped(line) if '"dynamic_skill"' in line else None
            load = found[0].get("attachment") if found else None
            if not isinstance(load, dict) or load.get("type") != "dynamic_skill" or found[1] < log.began:
                continue
            names, given, shown = load.get("skillNames"), load.get("skillDir"), load.get("displayPath")
            if not isinstance(names, list) or not isinstance(given, str) or not isinstance(shown, str) or leaf in names:
                return False
            rel = shown[:-len("/.claude/skills")] if shown.endswith("/.claude/skills") else ""
            if f"{rel}:{leaf}" in names:
                if not _relative(rel) or not os.path.isabs(given) or Path(given) != start / rel / ".claude" / "skills":
                    return False
                seen = True
    return seen


LISTED_CHARS = 1536  # the most of a skill's description and `when_to_use` a listing line shows


def _listed_as(path: Path, leaf: str) -> str | None:
    """A skill file's line in a skill listing, as Claude Code writes it, where this reader is sure of it: its
    `description`, or with none the body's first line that isn't empty, less a heading's opening hashes, then " - " and
    its `when_to_use` where it has one, with < and > as entities (measured on 2.1.351 and 2.1.352)."""
    raw = store.read_head(path, agents.HEAD_BYTES)
    head = raw.decode("utf-8-sig", "replace") if raw is not None else ""
    opener = agents._OPEN.match(head)
    text = agents.frontmatter(head) if opener else None
    if text is None or agents._odd_shape(text):
        return None
    state, entries = agents._shape(text)
    if state not in ("calm", "retry") or agents.rewritten(state, entries, ("description", "when_to_use")):
        return None
    described, when = _text_key(text, "description"), _text_key(text, "when_to_use")
    described = described.rstrip("\n") if described is not None else None
    when = when.replace("\n", " ") if when is not None else None
    if described is None and not _has_key(text, "description"):
        body = head[opener.end() + len(text):].split("\n", 1)[1:]
        first = next((line for line in "".join(body).split("\n") if line.strip()), "")
        heading = re.match(r" *#+[ \t]+(?=\S)", first)
        # Only the measured shapes: `# text`, `  # text` and `#<tab>text` lose their hashes, `#text` stays whole, and
        # any other `#` line isn't read.
        described = first[heading.end():].strip() if heading else \
            first.strip() if re.match(r"#+[^#\s]", first) or not first.lstrip().startswith("#") else None
        described = described or None
    if not described or when is None and _has_key(text, "when_to_use"):
        return None
    shown = (f"{described} - {when}" if when else described).replace("<", "&lt;").replace(">", "&gt;")
    return f"- {leaf}: {shown}" if len(shown) <= LISTED_CHARS else None


def _has_key(text: str, key: str) -> bool:
    return any(agents._keyed(agents._MAYBE_KEY, key).match(line) for line in text.split("\n") if key in line)


def _text_key(text: str, key: str) -> str | None:
    """A frontmatter key's text where this reader is sure of it: one plain or quoted value on its line, or a block in a
    shape measured on 2.1.351 and 2.1.352. Claude Code lists a folded block's lines and paragraphs joined by one space
    each, and `>` ends it with a line break. It lists a `description` that is a literal block (`|`, `|-`, `|+`) or a
    plain value over several lines with each run of line breaks as one space, a deeper line keeping its extra spaces,
    and a `when_to_use` literal block with each line break as a space."""
    value, sure = agents._scalar(text, key)
    if sure:
        return value
    lines = text.split("\n")
    keyed = [i for i, line in enumerate(lines) if key in line and agents._keyed(agents._MAYBE_KEY, key).match(line)]
    style = agents._uncomment(lines[keyed[0]][len(key) + 1:]) if len(keyed) == 1 else None
    if style is None or not lines[keyed[0]].startswith(f"{key}:"):
        return None
    block = []
    for line in lines[keyed[0] + 1:]:
        if line.strip() and not line.startswith(" "):
            break
        block.append(line)
    while block and not block[-1].strip():
        block.pop()
    if style in ("|", "|-", "|+"):
        return _literal(block, key, style)
    if style not in (">", ">-"):
        whole = lines[keyed[0]][len(key) + 1:].strip()
        return _plain_lines(style, block) if key == "description" and style == whole else None
    indents = {len(line) - len(line.lstrip(" ")) for line in block if line.strip()}
    if not block or not block[0].strip() and key != "description" or "\t" in "".join(block) or len(indents) != 1 \
            or any(not line.strip() and len(line) > min(indents) for line in block):
        return None
    return " ".join(line.strip() for line in block if line.strip()) + ("\n" if style == ">" else "")


def _literal(block: list[str], key: str, style: str) -> str | None:
    """A literal block's listed text, its line break kept at the end for `|` and `|+`, where the shape was measured: the
    first line sets the indent, a blank line holds no more than that, and in a `when_to_use` every line sits at it."""
    if not block or not block[0].strip() or "\t" in "".join(block):
        return None
    indent = len(block[0]) - len(block[0].lstrip(" "))
    if any(line.strip() and len(line) - len(line.lstrip(" ")) < indent or not line.strip() and len(line) > indent
           for line in block):
        return None
    body = "\n".join(line[indent:] if line.strip() else "" for line in block)
    if key != "description":
        if style != "|" or "\n\n" in body or any(line[indent] == " " for line in block):
            return None
        return body.replace("\n", " ") + "\n"
    return re.sub(r"\n+", " ", body) + ("" if style == "|-" else "\n")


def _plain_lines(first: str, block: list[str]) -> str | None:
    """A plain `description` over several lines, as Claude Code lists it: the words of each line joined by one space."""
    rest = [line.strip() for line in block if line.strip()]
    if not first or not rest or "\t" in "".join(block) or not agents._PLAIN.fullmatch(first) or agents._NOT_TEXT.fullmatch(first) \
            or any(not agents._PLAIN.fullmatch(line) or line.endswith(":") for line in rest):
        return None
    return " ".join([first, *rest])


def _bundled(name: str, project: Path, read: dict | None = None) -> bool:
    """Whether `name` is a skill Claude Code bundles and nothing turns it off: no variable in the environment or in a
    settings file's `env`, and no setting."""
    variables = ("CLAUDE_CODE_DISABLE_BUNDLED_SKILLS", *BUNDLED.get(name, ()))
    return name in BUNDLED and not any(map(_set, variables)) and settings.bundled_on(project, variables, read)


def _set(variable: str) -> bool:
    """Whether an environment variable is set to anything that may read as true."""
    value = (os.environ.get(variable) or "").strip().lower()
    return value not in ("", "0", "false", "no", "off")


def _plugins_moved(name: str, search: _Search, project: Path, began: float) -> bool:
    """Whether a plugin the name may reach changed since the start where it wasn't found, or a plugin that a folder the
    session loads plugins from held then is gone or another folder: Claude Code may run either."""
    roots = [root for root, _, _ in _plugin_matches(name, True, project)] if _plugin_style(name) else \
        [root for root, _ in _every_plugin(True, project, True)]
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
    (`colon`), how `enabledPlugins` sets each plugin id (`switch`), and what sets each start or main checkout skill and
    command file's model (`copies`). A folder changed since Claude Code read it at its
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
    tops += [root for root, _ in _every_plugin(True, project, True)]

    def fresh(folder: Path) -> bool:
        return str(folder) in around or any(folder == tree or tree in folder.parents for tree in trees)

    def kept(folder: Path) -> bool:
        # Claude Code writes in the config folder and the synced ones as it starts or syncs, so their times can't tell.
        if began is None or fresh(folder) or _written(folder, home) or \
                os.path.dirname(os.path.dirname(str(folder))) == str(synced):
            return True
        if os.path.lexists(folder):
            return not _new_at_start(folder, began)
        # Missing then where the folder above is unchanged, or is one Claude Code writes in as it starts: the config
        # folder, or a worktree this process made, the folder holding it or the .claude folder above that.
        up = next((p for p in folder.parents if os.path.lexists(p)), None)
        return up is not None and (fresh(up) or _written(up, home) or not _new_at_start(up, began))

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
    starts = [folder / ".claude" / kind for folder in (*roots, *mains) for kind in ("skills", "commands")]
    copies = _copies([f for f in dict.fromkeys(starts) if isinstance(held.get(str(f)), tuple)], began, fresh)
    return {"held": held, "groups": groups, "names": names, "colon": colon, "switch": switch, "copies": copies}


START_COPIES = 300  # start and main checkout skill and command files a session start reads, in all
FIELDS = ("fork", "model", "inherits", "agent", "sure", "name", "name_sure", "effort")


def _copies(folders: list[Path], began: float | None, fresh: Callable[[Path], bool]) -> dict[str, dict]:
    """For each start or main checkout skills or commands folder, what decides the model of each skill or command file
    in it, with the file's identity, by its path in the folder: a skill folder's SKILL.md, a command file, and a commands
    folder's skill folder. A file changed since Claude Code read it is None. A folder that holds more than START_COPIES
    files with the ones before it is left out, and so is every folder after it."""
    found: dict[str, dict] = {}
    left = START_COPIES
    for folder in folders if began is not None else ():
        files: dict[str, list | None] | None = {}
        try:
            with os.scandir(folder) as listing:
                for entry in itertools.islice(listing, SCAN_ENTRIES):
                    if _isdir(entry):
                        skill = [Path(entry.path) / "SKILL.md"] if folder.name == "skills" else _skill_in(entry.path)
                        paths = [p for p in skill if os.path.lexists(p)]
                    else:
                        paths = [Path(entry.path)] if folder.name == "commands" and entry.name.lower().endswith(".md") else []
                    left -= len(paths)
                    if left < 0:
                        files = None
                        break
                    for path in paths:
                        files[path.relative_to(folder).as_posix()] = _copy_of(path, began, fresh(path))
        except (OSError, ValueError):
            files = None
        if files is None:
            break
        found[str(folder)] = files
    return found


def _copy_of(path: Path, began: float, fresh: bool) -> list | None:
    """A file's device, number, size and times, the fields that decide its model and its folder's device and number,
    or None where it changed since `began` or has no number."""
    try:
        own, held = os.stat(path), os.stat(path.parent)
    except (OSError, ValueError):
        return None
    if not own.st_ino or _new_at_start(path, began) and not fresh:
        return None
    info = _read_file(path)
    return [own.st_dev, own.st_ino, own.st_size, own.st_mtime_ns, own.st_ctime_ns, {k: info[k] for k in FIELDS},
            [held.st_dev, held.st_ino]]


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
    """What declares the plugin's skills and commands. With no limit only a project's plugin is refused, which a marketplace
    entry describes only in a local marketplace, so no other entry is read."""
    return cfg._kept(("manifests", root, search.unsure), lambda: agents.manifests(root) if search.unsure
                     or agents.local_markets() else [agents.manifest(root)])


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


def _every_plugin(limited: bool, project: Path, starting: bool = False) -> list[tuple[Path, str]]:
    """Each plugin's folder, with where it comes from: this one, the installed ones less those `_unloaded_installs` gives,
    the project's skills folder's, and under a limit those with no install record. With `starting`, each installed one."""
    installed = agents.installed_roots()
    unloaded = set() if starting or not limited or not installed else _unloaded_installs(project)
    found = [(cfg.PLUGIN_ROOT, "plugin"), *((root, "plugin") for root in installed if root not in unloaded)]
    found += [(root, "project") for root, _ in _project_plugins(project)[0]]
    found = [(root, source) for root, _, source in _placed(project) if limited or source == "project"] + found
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
           held: bool = False, cache: dict | None = None, log: str | None = None) -> tuple[list[Found], bool, _Search]:
    """Every file a skill or command called `name` may be, wherever Claude Code loads one from, by folder name or the
    name its frontmatter gives (or, with `unsure`, a `name` this reader can't tell); whether the search stopped short of
    looking everywhere; and the search, with the files found only for a `name` it can't tell. A bare name walks the
    nested skills folders, the slow part in a large repository, unless a project, added or personal folder Claude Code
    loaded at start has a skill folder or a command file of exactly that name, which Claude Code runs over a nested one,
    and with no limit has read as it is (`_unloaded`); a nested twin can take the name from a skill that only its `name`
    gives. A colon name walks them only where a
    nested skill's `name` can hold it (`NO_NESTED`). `limited` adds the folders the session's first start looked in, and
    `held` says the mod holds every subagent to the limits. Under a limit without the mod no nested folder is walked:
    `strict` in the search says why the name is refused where a nested copy may take it, see `_strict`. `log` is the
    session's transcript, which may show a start skill's `paths` active, see `_active_paths`. A personal skill folder of
    the bare name that holds it leaves out the start, worktree and --add-dir copies and their commands, and no start,
    worktree, --add-dir or personal copy from a source `--setting-sources` leaves out is kept."""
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
    chain = {f / ".claude" for f in cfg.launch_folders()}
    loaded = chain | {base for base, source in bases if source == "user" and (sure or base.parent not in added)
                    and base.parent not in managed}
    # Measured on 2.1.351 and 2.1.352: Claude Code watches the start folder's own skills and commands folders, the
    # personal ones, an --add-dir folder's skills folder and a worktree's main checkout's skills folder where the worktree
    # had none, not a folder above the start folder.
    watched = {f / ".claude" for f in cfg.launch_folders()[:1]} | (loaded - chain)
    recorded = agents.recorded_through()
    watched_skills = watched | ({main / ".claude" for main, _, had, _ in recorded if not had} if recorded else skill_mains)

    def unread(hits: list[Found], base: Path, kind: str, seen: bool, source: str) -> None:
        """With no limit, whether Claude Code holds each start or main checkout copy in `hits` as it is now, and each
        other copy of it Claude Code may still run. A file of the name the session start recorded that the lookup didn't
        find, as one removed or renamed since, joins `hits`."""
        if limited or source != "project":
            return
        folder = base / kind
        kept = _start_copies(folder) or {}
        found = {path for path, _ in hits}
        for rel, entry in kept.items():
            path = folder / rel
            if path not in found and isinstance(entry, list) and _was_called(rel, entry, kind, leaf):
                if not _same_file(path, entry):
                    search.ghosts.add(path)
                hits.append((path, source))
        for path, _ in hits:
            search.copies[path] = (seen, _unloaded(path, base, kind, project, cache, seen, search.stuck))
            _hold(search, path, folder, seen, leaf)

    def outranks(folder: Path, entry: str, path: Path, hits: list[Found], mains: set[Path],
                 skill: bool = True) -> tuple[bool, bool]:
        """Whether a hit is the one that runs over a nested skill of the name, and over a listed folder's."""
        # A skill folder of exactly the name, in a folder Claude Code loaded at start, runs over a nested skill
        # (skills.md, "Load skills in monorepos"), and a skill that only gives the name in its `name` doesn't. Any other
        # folder, one a `/cd` moved to included, and another case are left to the walk. Measured on 2.1.351 and 2.1.352,
        # a worktree's main checkout's runs over a nested one too, where the worktree had no folder of the kind.
        base = folder.parent
        if base not in loaded and base not in mains or not any(found == path for found, _ in hits) \
                or not _exact(folder, entry):
            return False, False
        # Claude Code loads nothing from a source `--setting-sources` leaves out. Unread arguments let the copy hold.
        if not limited and left_out(base):
            return False, False
        if not limited and skill and _read(path)["paths"]:
            search.doubts.append((base, path, skill, "paths"))
            return False, False
        strict = limited and not held
        doubt = _sure_source(base, path, leaf, skill, project) if strict else ""
        if doubt:
            search.doubt = search.doubt or (path, doubt)
            search.doubts.append((base, path, skill, doubt))
            return False, False
        return base in loaded or strict, base.parent not in added

    home, given = store.claude_home(), _sources()

    def left_out(base: Path) -> bool:
        """Whether `--setting-sources` leaves out the source of the start or personal folder `base`."""
        return given is not None and base.parent not in managed and _source(base) not in given

    # Every folder but the nested ones is read first, so only nested ones can be left unread when the search stops.
    shadowed, own, kept, first = False, False, False, False
    if not prefix:
        # Measured on 2.1.351, 2.1.352 and 2.1.354: a personal copy runs over a project's, the nearest folder's over one
        # above it, any of them over an --add-dir folder's, and each skill over every command.
        tiers = [[home], *([f / ".claude"] for f in cfg.launch_folders()), skill_mains | command_mains, [f / ".claude" for f in added]]
        ranks: dict[Path, int] = {}
        for rank, tier in enumerate(tiers):
            for base in tier:
                ranks.setdefault(base, rank)
        holders: list[tuple[int, Path, Path, bool]] = []
        lent, read = range(len(roots), len(roots) + len(added)), []  # where the added folders sit in skill_bases
        for i, (base, source) in enumerate(skill_bases):
            hits = _in_skills(base / "skills", leaf, source, search)
            wins = outranks(base / "skills", leaf, base / "skills" / leaf / "SKILL.md", hits, skill_mains)
            # With no limit, a copy Claude Code may not have read as it is now holds nothing.
            entry = base / "skills" / leaf / "SKILL.md"
            unread(hits, base, "skills", base in watched_skills, source)
            why = (search.copies[entry][1] if entry in search.copies else _unloaded(
                entry, base, "skills", project, cache, base in watched_skills, search.stuck)) \
                if not limited and any(wins) else ""
            shadowed = shadowed or wins[0] and not why
            holds = bool(wins[1]) and (not (added or listed or limited) or _named_at_start(entry, base, SKILL_BYTES))
            mine = base == home and holds and _holds_name(entry, base, limited)
            own, kept = own or holds and bool(added or listed), kept or holds and not why
            first = first or mine and not why
            _freshen(search, why if wins[0] and base != home or mine else "", entry)
            read.append((base, i in lent, hits))
            holders += [(ranks[base], base, entry, True)] if any(wins) and not why else []
        # A managed skill runs over a personal one, and no probe has loaded one.
        first = first and not any(hits for base, _, hits in read if base.parent in managed)
        # Measured on 2.1.351 and 2.1.352: until its `paths` match, Claude Code gives the bare name to a nested copy.
        if not limited and not shadowed and len(search.doubts) == 1:
            base, path = search.doubts[0][:2]
            if _active_paths(leaf, search, project, log, cache, False):
                search.active = shadowed = True
                holds = base.parent not in added and (not (added or listed) or _named_at_start(path, base, SKILL_BYTES))
                own, kept = own or holds and bool(added or listed), kept or holds
        # Measured on 2.1.351: an added folder's skill is `folder:skill` where a project or personal skill folder
        # has the name, while a project's command leaves it the plain name.
        commands = []
        for base, source in command_bases:
            hits = _in_commands(base / "commands", [], leaf, source, search)
            # Measured on 2.1.351 and 2.1.352: a command of the start folder's chain, an --add-dir folder or your own,
            # a file or a folder's SKILL.md, runs over a nested skill of the name.
            file = base / "commands" / f"{leaf}.md"
            wins = outranks(base / "commands", file.name, file, hits, command_mains, False)
            if not any(wins):
                file = next((path for path, _ in hits if path.parent == base / "commands" / leaf), file)
                wins = outranks(base / "commands", leaf, file, hits, command_mains, False)
            # Measured on 2.1.351 and 2.1.352: an --add-dir folder's command kept the copy read at the start.
            seen = base in watched and base.parent not in added
            unread(hits, base, "commands", seen, source)
            why = (search.copies[file][1] if file in search.copies else _unloaded(
                file, base, "commands", project, cache, seen, search.stuck)) if not limited and wins[0] else ""
            shadowed = shadowed or wins[0] and not why
            _freshen(search, why, file)
            holds = bool(wins[1]) and (not (listed or limited) or _named_at_start(file, base, FILE_BYTES))
            own, kept = own or holds and bool(listed), kept or holds and not why and source == "project"
            commands.append((base, hits))
            holders += [(len(tiers) + ranks[base], base, file, False)] if wins[0] and not why else []
        copies = [(ranks.get(base, -1), base, hits) for base, added_here, hits in read if not (added_here and own)] \
            + [(len(tiers) + ranks[base] if base in ranks else -1, base, hits) for base, hits in commands]
        # Only a fork, or a file that can't be read, may be refused, and with no limit only a project's.
        lowest = max((rank for rank, _, hits in copies for path, source in hits if limited or source == "project"
                      if (info := _read(path, search))["fork"] or not info["sure"]), default=-1) if holders else -1
        # The mod holds whichever copy forks. A copy in a folder with no rank, as a /cd reached or a managed one, stays.
        top = next((rank for rank, base, path, skill in sorted(holders) if rank < lowest and _holds_name(path, base, limited)
                    and (not limited or _named_at_start(path, base, SKILL_BYTES if skill else FILE_BYTES))
                    and (held or not _sure_source(base, path, leaf, skill, project))), math.inf)
        # Claude Code runs a personal skill over a start, worktree or --add-dir skill and over a command of the name.
        found += [hit for rank, base, hits in copies if not (left_out(base) or rank > top
                                                             or first and base != home and base.parent not in managed)
                  for hit in hits]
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
        if limited and not held:
            shadowed = shadowed or _active_paths(leaf, search, project, log, cache)
            search.shadowed, search.bundled = shadowed, not shadowed and _bundled(leaf, project, cache)
            search.strict = "" if shadowed or search.bundled else "nested"
            return found, search.cut, search
        if shadowed:  # no nested skill runs over it, so the walk can't change what runs
            search.shadowed = True
            return found, search.cut, search
        if not limited and given is not None and "project" not in given:
            return found, search.cut, search  # Claude Code loads no nested skill then
        for skills in _nested(folders, search, added):
            found += _in_skills(skills, leaf, "project", search)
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
            firm = [path for path, _ in hits if path not in search.guessed]
            answers = bool(firm) and (not limited or held or root == cfg.PLUGIN_ROOT or _answers(
                root, name[:len(name) - len(rest) - 1], project, name))
            if answers and limited and not held and root != cfg.PLUGIN_ROOT:
                doubt = next((d for path in firm if (d := _plugin_sure(root, path, project))), "")
                search.doubt = search.doubt or (doubt and (firm[0], doubt)) or None
                answers = not doubt
            elif firm and not answers and _market_moved(root):
                search.doubt = search.doubt or (firm[0], "market")
            shadowed = shadowed or answers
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
    starts, commanded = {f / ".claude" for f in cfg.launch_folders()} | command_mains | {store.claude_home()} | {
        f / ".claude" for f in added}, False
    for base, source in command_bases + beside:
        hits = _commands(base / "commands", prefix, leaf, source, search)
        # Measured on 2.1.351 and 2.1.352: a command in a folder below a start, personal or --add-dir commands folder,
        # `q/deploy.md` called as `q:deploy`, runs over a nested skill offered by that name.
        file = base.joinpath("commands", *prefix, f"{leaf}.md")
        if base in starts and not any("/" in part for part in prefix) and any(path == file for path, _ in hits) \
                and _exact(file.parent, file.name) and limited and not held and not commanded:
            doubt = _sure_source(base, file, name, False, project)
            commanded = not doubt
            search.doubt = search.doubt or (doubt and (file, doubt)) or None
        found += hits
    if all(map(_safe, below)) and not (commanded or limited and not held and shadowed):
        for folder in folders:  # a skills folder below the folder, as `apps/web:deploy` names one
            found += _in_skills(folder.joinpath(*below) / ".claude" / "skills", leaf, "project", search)
    mark = len(search.looked)
    for base, source in skill_bases + beside:  # a skill whose folder or `name` has the colon in it
        found += _in_skills(base / "skills", leaf, source, search, whole=name)
    # Claude Code runs the plugin's own over a project skill whose `name` gives the colon name, though not over a skill
    # folder of exactly that name, which `_colon_gone` checks.
    search.broad = set(search.looked[mark:]) - set(search.looked[:mark])
    walks = not NO_NESTED.search(name)
    if limited and not held:
        shadowed = search.answered = shadowed and not search.cut
        # Measured on 2.1.351 and 2.1.352: a plugin's own skill and a project command run over a nested `dir:skill`.
        search.strict = "named" if walks else "" if shadowed or commanded else "qualified"
        return found, search.cut and not (shadowed or commanded), search
    for skills in _nested(folders, search, added) if walks else ():
        found += _in_skills(skills, leaf, "project", search, whole=name)
    shadowed = search.answered = shadowed and not search.cut
    return found, search.cut and not shadowed, search


def _marks(search: _Search) -> tuple[int, int]:
    return len(search.looked), len(search.dropped)


def _inside_plugin(search: _Search, root: Path, hits: list[Found], marks: tuple[int, int]) -> None:
    """Keeps `root` as the plugin folder of the files found in it, of those dropped for their size, and of the folders
    listed since `marks`."""
    search.homes.update((path, root) for path in [*(path for path, _ in hits), *search.dropped[marks[1]:]])
    for folder in search.looked[marks[0]:]:
        search.within.setdefault(folder, root)


def _answers(root: Path, own: str, project: Path, name: str) -> bool:
    """Whether Claude Code surely loaded the plugin at `root` as `own` when it started, for `name`: the only enabled
    `--plugin-dir` or CLAUDE_CODE_PLUGIN_DIRS plugin of that name, or the only install of it that `enabledPlugins`
    switched on, with no such plugin and no managed id of the name ahead of it (plugins/loading.md, "Find where a plugin
    came from" and "Name conflicts")."""
    argv, _, sure = _launch()
    plugins, unread = _unrecorded(project)
    unread = _unread(unread, name, project)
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
    if _market_moved(root) or inline or root not in _installed(project) or any(key not in ids for key in locked) or not (
            given == own or given is None and any(key.rpartition("@")[0] == own for key in ids)):
        return False
    if any(r != root and own in _install_names(r) and r not in _unloaded_installs(project) for r in _installed(project)):
        return False
    return any(_switch(project, key) == (True, True) for key in ids)


def _market_moved(root: Path) -> bool:
    """Whether a local marketplace of the plugin at `root` may have changed since Claude Code started, which records a new
    folder in the start that still runs the plugin from the old one (measured on 2.1.354 and 2.1.355)."""
    return any(agents.market_moved(key.rpartition("@")[2]) for key in agents.plugin_ids(root))


def _installed(project: Path) -> list[Path]:
    """Each folder an installed plugin may run from, those a setting alone switches on included."""
    return list(dict.fromkeys([*agents.installed_roots(), *(root for root, _, _ in _placed(project))]))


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
    return began is not None and _changed(path, top, began) is None and _keeps_name(path, most)


def _keeps_name(path: Path, most: int) -> bool:
    """Whether a skill folder's SKILL.md or a command file loads for its size and names no other."""
    if not _fits(path, most):
        return False
    info = _read(path)
    return info["name_sure"] and info["name"] in (None, path.parent.name if path.name == "SKILL.md" else path.stem)


# Measured on 2.1.351 and 2.1.352: a skill or command written in a folder watched from the start first ran 4.1 to 4.5 s
# later, 22 runs.
RELOAD_SECONDS = 10.0
# Claude Code has read a change in a watched folder once the window has passed, so Claude can call again itself.
AGAIN = ("Wait about {seconds} seconds (for example, run `sleep {seconds}`), then call {skill} again: by then "
         "Claude Code has {seen}, and the router judges that copy.")
UNREAD_ADVICE = {
    "wait": ". Or wait about {seconds} seconds (for example, run `sleep {seconds}`), then call {skill} again: by then "
            "Claude Code has read {shown}, changed just now, and the router judges that copy",
    "restart": ", or to restart Claude Code so it loads {shown}, made or changed since it started"}


def _again(skill: str, seen: str) -> str:
    """The wait line: Claude calls `skill` again once Claude Code has `seen` the change."""
    return AGAIN.format(seconds=round(RELOAD_SECONDS), skill=skill, seen=seen)


def _sooner(was: str, why: str) -> str:
    """The advice to keep of two: a restart over a wait, and either over none."""
    return was if was == "restart" or why not in UNREAD_ADVICE else why


def _told(search: _Search, path: Path, why: str) -> str:
    """The advice `why` for `path`, a restart where a wait could repeat."""
    return "restart" if why == "wait" and path in search.stuck else why


def _freshen(search: _Search, why: str, path: Path) -> None:
    """Keeps `why` and its copy `path` in `search` where it is the sooner advice."""
    kept = _sooner(search.fresh, _told(search, path, why))
    if kept != search.fresh:
        search.fresh, search.fresh_at = kept, path


def _advice(search: _Search, project: Path, skill: str) -> str:
    """The wait or restart advice for the copy that would hold the name, for a refusal's end."""
    if search.fresh not in UNREAD_ADVICE or search.fresh_at is None:
        return ""
    return UNREAD_ADVICE[search.fresh].format(seconds=round(RELOAD_SECONDS), skill=skill,
                                              shown=_shown(search.fresh_at, project))


def _unread_copy(why: str, path: Path, skill: str, it: str, project: Path, gone: bool = False, stuck: bool = False) -> str:
    """The refusal of a start or main checkout file whose copy Claude Code runs the hook can't know: one the session start
    recorded no copy of, or one changed in a way the hook didn't see, see `_hold`. `gone` is a file removed or renamed, or
    one whose `name` no longer gives the name, and `stuck` one whose wait could repeat."""
    shown = _shown(path, project)
    if gone and os.path.isfile(path):
        if why == "wait":
            return (f"{shown} changed just now and no longer gives {_name_of(skill, it)}, and Claude Code may still run "
                    f"a copy of {skill} it read before, which the router can't read, so {it} can't run yet. "
                    f"{_again(skill, 'read ' + shown)}")
        return (f"{shown} changed since this Claude Code process started and no longer gives {_name_of(skill, it)}, and "
                f"Claude Code may still run a copy of {skill} it loaded, which the router can't read, so {it} can't run. Ask the user "
                f"to {RESTART_ANY}, so it loads {shown} as it is now.")
    if gone and why == "wait":
        return (f"{shown} was removed or renamed just now, and Claude Code may still run a copy of {skill} it read "
                f"before, which the router can't read, so {it} can't run yet. {_again(skill, 'seen it go')}")
    if gone:
        return (f"{shown} was removed or renamed after this Claude Code process started, and Claude Code may still run "
                f"a copy of {skill} it loaded, which the router can't read, so {it} can't run. Ask the user to "
                f"{RESTART_ANY}, so it drops the copy it loaded.")
    if why == "wait":
        return (f"{shown} was made or changed just now, and Claude Code may not have read it yet and may still run an "
                f"older copy of {skill}, which the router can't read, so {it} can't run yet. "
                f"{_again(skill, 'read ' + shown)}")
    how = "keeps changing or its time is ahead of the clock" if stuck else \
        "was made or changed after this Claude Code process started"
    return (f"{shown} {how}, and Claude Code may not have read it and may still run an older copy of {skill}, which the "
            f"router can't read, so {it} can't run. Ask the user to {RESTART_ANY}, so it loads {shown} as it is now.")


def _name_of(skill: str, it: str) -> str:
    return "that name" if skill == "the skill" else f"the name {it}"


def _held_line(info: dict, path: Path, skill: str, it: str, model: str, where: str, project: Path, gone: bool,
               mod: bool) -> str:
    """The refusal of a copy Claude Code may still run that isn't the file as it is now. `gone` is a file removed or
    renamed; one still there whose `name` gives another name reads as changed. Only where the mod runs does a limit
    hold that copy, as without it a limit refuses a file changed since the start."""
    shown = _shown(path, project)
    gone = gone and not os.path.isfile(path)
    what = "was removed or renamed" if gone else "changed"
    limit = ", or to change max_tier or min_tier in /config" if mod else ""
    if info["held"] == "wait":
        seen = "seen it go" if gone else f"read {shown}"
        return (f"{shown} {what} just now, and Claude Code may still run the copy of {skill} it read before, whose "
                f"subagent runs on {model}, {where}, so {it} can't run yet. {_again(skill, seen)}"
                + (" Or ask the user to change max_tier or min_tier in /config." if mod else ""))
    then = "drops the copy it loaded" if gone else f"loads {shown} as it is now"
    return (f"{shown} {what} since this Claude Code process loaded it, and Claude Code may still run the copy of {skill} "
            f"it loaded, whose subagent runs on {model}, {where}, so {it} can't run. Ask the user to {RESTART_ANY}, so "
            f"it {then}{limit}.")


def _just_changed(path: Path) -> str:
    """`_wait` for `path` by its own time, or that of the nearest folder above it that is there."""
    for step in (path, *list(path.parents)[:4]):
        when = _newest(step)
        if when is not None:
            when = _on_clock(when)
            # Settled by its own time, the file keeps the wait its folder's time began, see `_unloaded`.
            return "" if when is not None and store.now() - when >= RELOAD_SECONDS else _wait(path, when)
    return ""


def _start_copies(folder: Path) -> dict | None:
    """What the session start recorded of the start or main checkout skills or commands folder `folder`, or None."""
    copies = agents.recorded_skills().get("copies")
    kept = copies.get(str(folder)) if isinstance(copies, dict) else None
    return kept if isinstance(kept, dict) else None


def _start_copy(path: Path, folder: Path) -> list | None:
    """The session start's record of `path` in `folder` (`_copy_of`), [] for a file made since then, or None where it
    has no record that tells."""
    kept = _start_copies(folder)
    if kept is None or folder not in path.parents:
        return None
    entry = kept.get(path.relative_to(folder).as_posix(), [])
    if entry == []:
        return entry
    ok = isinstance(entry, list) and len(entry) in (6, 7) and all(isinstance(n, int) for n in entry[:5]) \
        and isinstance(entry[5], dict) and (len(entry) == 6 or isinstance(entry[6], list) and len(entry[6]) == 2
                                            and all(isinstance(n, int) for n in entry[6]))
    return entry if ok else None


def _identity(path: Path) -> list | None:
    """A file's device, number, size and times, as `_copy_of` keeps them, or None where it isn't there."""
    try:
        own = os.stat(path)
    except (OSError, ValueError):
        return None
    return [own.st_dev, own.st_ino, own.st_size, own.st_mtime_ns, own.st_ctime_ns]


def _same_file(path: Path, entry: list) -> bool:
    own = _identity(path)
    return own is not None and own == entry[:5]


def _moved_in(folder: Path, entry: list) -> bool:
    """Whether the folder holding a recorded file isn't the one the start recorded, as one renamed or linked in."""
    if len(entry) < 7:
        return False
    try:
        own = os.stat(folder)
    except (OSError, ValueError):
        return True
    return [own.st_dev, own.st_ino] != entry[6]


def _was_called(rel: str, entry: list, kind: str, leaf: str) -> bool:
    """Whether the file the session start recorded at `rel` in a skills or commands folder went by the bare name `leaf`."""
    fields = entry[5] if isinstance(entry, list) and len(entry) > 5 and isinstance(entry[5], dict) else {}
    return _goes_by(rel, fields, kind, leaf)


def _goes_by(rel: str, fields: dict, kind: str, leaf: str) -> bool:
    """Whether a copy with `fields` (`FIELDS`) at `rel` in a skills or commands folder goes by the bare name `leaf`."""
    first, _, rest = rel.partition("/")
    if kind == "commands" and not rest:
        return first[-3:].lower() == ".md" and _same(first[:-3], leaf)
    named = fields.get("name") if fields.get("name_sure") and kind == "skills" else None
    return _same(first, leaf) or isinstance(named, str) and _same(_tail(named), leaf)


def _change_time(path: Path, folder: Path) -> float | None:
    """When the change to `path` in `folder` was made: by the file and its folder, and on Windows, which shows a rename
    into the name only on the folder above, by `folder` too. For a file gone with its folder, by the nearest folder up to
    the one holding `.claude`. None where none of them is there."""
    steps = (path, path.parent, folder) if WRITE_TIMES else (path, path.parent)
    times = [when for step in steps if (when := _newest(step)) is not None]
    if times:
        return max(times)
    return next((when for step in (folder, folder.parent, folder.parent.parent) if (when := _newest(step)) is not None),
                None)


def _renamed(folder: Path) -> float | None:
    """When `folder` was renamed, where its status changed after its listing did, as a rename into the name shows."""
    try:
        own = os.stat(folder)
    except (OSError, ValueError):
        return None
    return _newest(folder) if own.st_ctime_ns > own.st_mtime_ns else None


def _unloaded(path: Path, base: Path, kind: str, project: Path, read: dict | None, watched: bool,
              stuck: set[Path]) -> str:
    """With no limit, why Claude Code may not hold the copy `path` in `base / kind` as it is now: "restart" where it
    changed since the start and that folder was missing then, is another folder or wasn't recorded, which Claude Code
    never reads again, or isn't `watched` for changes, or a `ConfigChange` hook may block the reload; "wait" where it
    changed in the last few seconds; else "". Where the session start recorded the file, a change is a file of another
    identity, so one made beside it is none, and off Windows, where a write or a rename into the name moves the file's
    own time, a file still there, or one made since the start, is timed by itself and a folder renamed into place. A
    file in a folder other than the one recorded, or older than the start, was moved in, so its folder times it too.
    "" too where the process start can't be read. A wait that could repeat also puts `path` in `stuck`, see `_wait`."""
    began = launch.started(os.environ.get("CLAUDE_PID"))
    if began is None:
        return ""
    folder = base / kind
    start = _start_copy(path, folder)
    if start is None:
        if _changed(path, base, began) is None:
            return ""
    elif start == [] and not os.path.lexists(path) or start and _same_file(path, start):
        return ""
    was = _held().get(str(folder), ())
    if was is None or was == () or not agents.same_folder(folder, was) or not watched \
            or settings.change_hooked(project, read):
        return "restart"
    when = _newest(path) if start is not None and not WRITE_TIMES else None
    when = None if when is None or when < began or start and _moved_in(path.parent, start) else \
        max(when, _renamed(path.parent) or when)
    when = _change_time(path, folder) if when is None else when
    why = _wait(path, _on_clock(when))
    if why == "stuck":
        stuck.add(path)
    return "wait" if why else ""


# A change time this far ahead of the clock was set, not made: one read in whole seconds runs up to 2.03 s ahead.
AHEAD_SECONDS = 3.0
WAITS_KEPT_SECONDS = 600.0  # a file's waits older than this count for nothing


def _on_clock(when: float | None) -> float | None:
    """`when`, or `math.inf` where the clock can't place it, ahead of it: the status time off Windows, else any time."""
    return when if when is None or when <= store.now() + AHEAD_SECONDS else math.inf


def _wait(path: Path, when: float | None) -> str:
    """"wait" where `path` changed at `when`, from `_on_clock`, in the last `RELOAD_SECONDS`, else "". "stuck" where a
    wait could repeat, so Claude is told to restart: at a time the clock can't place, or at a change made since the second
    wait for `path`, `RELOAD_SECONDS` or more after it, as a file rewritten all the time shows. The first such change after
    one wait gets the second, since a person may save twice. A change time that stays put settles. The wait is kept until
    the file settles, runs or Claude writes it, for `WAITS_KEPT_SECONDS`."""
    now = store.now()
    if when is None or now - when >= RELOAD_SECONDS:
        _end_waits([path])
        return ""
    if when == math.inf:
        return "stuck"
    at, change, count = _waits().get(str(path)) or (now, when, 0)
    if not 0 <= now - at < WAITS_KEPT_SECONDS:
        count = 0
    if not count or count == 1 and now - at >= RELOAD_SECONDS and when > change:
        _note_waits({str(path): [now, when, count + 1]})
        return "wait"
    return "stuck" if now - at >= RELOAD_SECONDS and when > change else "wait"


def _waits() -> dict[str, list]:
    """The wait of each file that `_wait` goes by in this Claude Code process, by path: when, the change time it waited
    on, and 1, or 2 for a second wait."""
    pid = os.environ.get("CLAUDE_PID")

    def read() -> dict[str, list]:
        entry = store.load_part(REFUSED_FILE, pid)
        waits = entry.get("waits") if agents._same_start(entry, launch.started(pid)) else None
        return {key: first for key, first in waits.items() if isinstance(first, list) and len(first) == 3
                and all(map(store.is_number, first))} if isinstance(waits, dict) else {}
    return cfg._kept(("waits", pid), read)


def _end_waits(paths: Iterable[Path]) -> None:
    kept = _waits()
    ended = {key: None for key in map(str, paths) if key in kept}
    if ended:
        _note_waits(ended)


def _note_waits(changes: dict[str, list | None]) -> None:
    """Keeps or, for None, drops the wait of each path in `changes`, see `_waits`."""
    pid = os.environ.get("CLAUDE_PID")
    began = launch.started(pid)
    if began is None or not pid:
        return

    def change(entry: dict) -> None:
        if not (agents._same_start(entry, began) and isinstance(entry.get("files"), dict)):
            entry.clear()
            entry.update(started=began, files={})
        waits = entry.pop("waits", None)
        waits = waits if isinstance(waits, dict) else {}
        for key, first in changes.items():
            waits.pop(key, None)
            if first is not None:
                waits[key] = first
        if waits:
            entry["waits"] = dict(list(waits.items())[-KEPT_REFUSED:])
    try:
        store.update_part(REFUSED_FILE, pid, change, _gone)
    except OSError:
        pass
    (cfg.memo or {}).pop(("waits", pid), None)


JUDGED = ("fork", "model", "inherits", "agent", "sure")
SEEN_FILE = "skill-copies"
KEPT_SEEN = 64  # start and main checkout files one Claude Code process keeps what it saw of, the latest
SEEN_COPIES = 8  # copies of one file kept
OWN_READ_SECONDS = 2.0  # Claude Code reads its own write in the start skills folder 0.3 s on (2.1.351 and 2.1.352)
OWN_REWRITE_SECONDS = 5.0  # a PostToolUse formatter runs beside the hook, so its rewrite lands within this of the note
MODEL_KEYS = (*JUDGED, "name", "name_sure")


def _fields(info: dict | None) -> dict | None:
    return None if info is None else {key: info[key] for key in FIELDS}


def _differs(was: dict, now: dict | None) -> bool:
    return now is None or any(was.get(key) != now.get(key) for key in JUDGED)


def _same_model(was: object, now: object) -> bool:
    return isinstance(was, dict) and isinstance(now, dict) and all(was.get(key) == now.get(key) for key in MODEL_KEYS)


def _rewrite(path: Path, own: list, now: dict | None) -> bool:
    """Whether `path` is Claude's own write rewritten right after, as a format-on-write hook does, with the fields that
    decide its model and name kept."""
    when = _newest(path)
    return len(own) == 3 and _same_model(own[2], now) and when is not None and 0 <= when - own[0] <= OWN_REWRITE_SECONDS


def _hold(search: _Search, path: Path, folder: Path, watched: bool, leaf: str) -> None:
    """With no limit, for a start or main checkout file called `leaf` whose folder the session start recorded: each copy
    of `leaf` Claude Code may still run that isn't the file now goes in `search.held`, and the advice where the hook can't
    know that copy in `search.unknown`. Unwatched, a changed file that any known copy forks needs a restart, since a
    reload of a watched folder reads it again. Watched, within `RELOAD_SECONDS`, the copies are the last settled and each
    seen since, and a file of no known identity waits, since a copy in between may fork. Claude's own write, or its
    rewrite by a formatter that keeps its model, settles `OWN_READ_SECONDS` on. With a `ConfigChange` hook or a swapped
    folder they are the start's too, and that miss needs a restart where a known copy forks."""
    start = _start_copy(path, folder)
    if start is None:
        return
    why = search.copies[path][1]
    ident = _identity(path)
    now = None if path in search.ghosts or not os.path.lexists(path) else _fields(_read(path, search))
    was, was_id = (start[5], start[:5]) if start else (None, None)
    obs = _seen_of(str(path))
    own = obs.get("own")
    last = own or obs.get("wrote")
    rewrote = bool(last) and ident is not None and last[1] != ident and _rewrite(path, last, now)
    if why == "wait" and own and (own[1] == ident or rewrote) and store.now() - own[0] >= OWN_READ_SECONDS:
        obs = {"settled": now, "at": own[0], "id": ident, "seen": [], "missed": False}
    seen = obs["seen"]
    settled, at, settled_id = (obs["settled"], obs["at"], obs["id"]) if "settled" in obs else (was, 0, was_id)
    rel = path.relative_to(folder).as_posix()

    def fork(copy: dict | None) -> bool:
        return isinstance(copy, dict) and bool(copy.get("fork")) and _goes_by(rel, copy, folder.name, leaf)
    missed = obs["missed"] or not rewrote and ident not in (was_id, settled_id, *(i for _, _, i in seen))
    refuse, older = "", []
    if why == "restart" and not watched:
        refuse = "restart" if any(map(fork, (was, settled, now, *(c for c, _, _ in seen)))) else ""
    elif why == "restart":
        older = [was, settled, *(c for c, _, _ in seen)]
        refuse = "restart" if missed and any(map(fork, (now, *older))) else ""
    elif why == "wait":
        older = [settled, *(copy for copy, when, _ in seen if when >= at)]
        refuse = "wait" if missed else ""
    if why == "" and watched and (now != settled or ident != settled_id):
        search.observed[str(path)] = {"settled": now, "at": store.now(), "id": ident, "seen": []}
    elif why and (missed != obs["missed"] or all(c != now or i != ident for c, _, i in seen)):
        kept = {k: obs[k] for k in ("settled", "at", "id", "own", "wrote") if k in obs}
        add = [[now, store.now(), ident]] if all(c != now or i != ident for c, _, i in seen) else []
        search.observed[str(path)] = {**kept, "seen": [*seen, *add][-SEEN_COPIES:], "missed": missed}
    held: list[dict] = []
    for copy in older:
        if isinstance(copy, dict) and _goes_by(rel, copy, folder.name, leaf) and _differs(copy, now) \
                and all(_differs(copy, other) for other in held):
            held.append(copy)
    search.held[path] = [{**_UNREAD_INFO, **copy, "held": _told(search, path, why)} for copy in held]
    if refuse:
        search.unknown[path] = _told(search, path, refuse)


_UNREAD_INFO = {"fork": False, "model": None, "inherits": False, "agent": None, "name": None, "effort": None,
                "sure": False, "name_sure": False, "conditional": True, "aliased": True, "manual": True, "paths": False}


def _seen_of(key: str) -> dict:
    """`_observed` for one file, with what isn't of its shape left out. An identity that can't be read matches none."""
    obs = _observed().get(key)
    obs = obs if isinstance(obs, dict) else {}
    raw = obs.get("seen")
    seen = [[item[0], item[1], item[2] if len(item) == 3 and _identified(item[2]) else False]
            for item in (raw if isinstance(raw, list) else ()) if isinstance(item, list) and len(item) in (2, 3)
            and isinstance(item[0], dict) and isinstance(item[1], (int, float))]
    kept = {"seen": seen, "missed": obs.get("missed") is True}
    own = obs.get("own")
    if isinstance(own, list) and len(own) in (2, 3) and isinstance(own[0], (int, float)) and _identified(own[1]) \
            and (len(own) == 2 or own[2] is None or isinstance(own[2], dict)):
        kept["own"] = own
    wrote = obs.get("wrote")
    if isinstance(wrote, list) and len(wrote) == 3 and isinstance(wrote[0], (int, float)) and _identified(wrote[1]) \
            and (wrote[2] is None or isinstance(wrote[2], dict)):
        kept["wrote"] = wrote
    if (obs.get("settled") is None or isinstance(obs.get("settled"), dict)) and "settled" in obs \
            and isinstance(obs.get("at"), (int, float)):
        ident = obs.get("id", False)
        kept.update(settled=obs["settled"], at=obs["at"], id=ident if ident is None or _identified(ident) else False)
    return kept


def _identified(value: object) -> bool:
    return isinstance(value, list) and len(value) == 5 and all(isinstance(n, int) for n in value)


def _observed() -> dict:
    """What this Claude Code process's hooks saw of start and main checkout files, by path: the copy last seen settled
    (`settled`, None for a file gone), when and its identity (`id`), each copy seen since (`seen`), with when and its
    identity, whether a change the hook didn't see came since (`missed`), and Claude's own last write (`wrote`), with
    when, its identity and its fields, also kept as `own` where Claude Code reads it soon."""
    pid = os.environ.get("CLAUDE_PID")

    def read() -> dict:
        entry = store.load_part(SEEN_FILE, pid)
        files = entry.get("files") if agents._same_start(entry, launch.started(pid)) else None
        return files if isinstance(files, dict) else {}
    return cfg._kept(("seen copies", pid), read)


def _keep_observed(changes: dict[str, dict]) -> None:
    pid = os.environ.get("CLAUDE_PID")
    began = launch.started(pid)
    if began is None or not pid or not changes:
        return

    def change(entry: dict) -> None:
        if not (agents._same_start(entry, began) and isinstance(entry.get("files"), dict)):
            entry.clear()
            entry.update(started=began, files={})
        files = entry["files"]
        for key, value in changes.items():
            files.pop(key, None)
            files[key] = value
        for old in list(files)[:-KEPT_SEEN]:
            del files[old]
    try:
        store.update_part(SEEN_FILE, pid, change, _gone)
    except OSError:
        pass
    (cfg.memo or {}).pop(("seen copies", pid), None)


def note_written(file: object, project: Path, read: dict | None = None, original: object = None) -> None:
    """After an Edit or Write with no limit set, for a start or main checkout skill or command file the session start
    recorded the folder of: the copy joins the copies seen, and is kept as `wrote`, so a formatter's rewrite of it that
    keeps its model counts as that copy. Claude Code reads Claude's own write in the start folder's skills folder about
    0.3 s on, so there with no `ConfigChange` hook it is kept as `own` too, settled `OWN_READ_SECONDS` on where the file
    is still that copy. Where the file's text before the write (`original`) has fields other than the last copy the hook
    knows, a change it didn't see came first: that copy joins the copies seen, and the file counts as missed, with
    neither."""
    if not isinstance(file, str) or not os.path.isabs(file) or "\0" in file:
        return
    path = Path(file)
    folder = path.parent.parent if path.name == "SKILL.md" else path.parent
    entry = _start_copy(path, folder) if folder.name in ("skills", "commands") and folder.parent.name == ".claude" \
        else None
    if entry is None or not os.path.isfile(path):
        return
    _end_waits([path])
    at = store.now()  # before the file is read, so a formatter's rewrite after the read times after this
    now, ident = _fields(_read_file(path)), _identity(path)
    obs = _seen_of(str(path))
    seen, missed, unseen = obs["seen"], obs["missed"], False
    if isinstance(original, str):
        was = _fields(_read_file(path, text=original[:agents.HEAD_BYTES].encode("utf-8", "replace")))
        last = seen[-1][0] if seen else obs["settled"] if "settled" in obs else entry[5] if entry else None
        if not _same_model(last, was):
            seen, missed, unseen = [*seen, [was, at, False]], True, True
    start = cfg.launch_folders()[:1]
    read_soon = bool(start) and folder == start[0] / ".claude" / "skills" and not unseen \
        and not settings.change_hooked(project, read)
    new = all(copy != now or own != ident for copy, _, own in seen)
    mine = {} if unseen else {"wrote": [at, ident, now], **({"own": [at, ident, now]} if read_soon else {})}
    kept = {k: obs[k] for k in ("settled", "at", "id") if k in obs}
    _keep_observed({str(path): {**kept, "seen": [*seen, *([[now, at, ident]] if new else [])][-SEEN_COPIES:],
                                "missed": missed, **mine}})


def _holds_name(path: Path, base: Path, limited: bool) -> bool:
    """Whether a skill or command file of exactly the name, in the `.claude` or config folder `base`, is the copy a call
    runs over each one ranked below it: it names itself, keeps nothing back, has no frontmatter Claude Code may drop, lets
    a Skill call and a typed command run it, and under a limit its source surely loads."""
    info, raw = _read(path), store.read_head(path, agents.HEAD_BYTES)
    return info["name_sure"] and info["name"] in (None, path.parent.name if path.name == "SKILL.md" else path.stem) and not (
        info["conditional"] or info["aliased"] or info["manual"]) and raw is not None \
        and not _HIDDEN_KEY.search(raw.decode("utf-8", "replace")) and (not limited or _source(base) in _loads_from())


def _sources() -> frozenset[str] | None:
    """The settings sources the session reads, by `--setting-sources`, which the Agent SDK passes from `settingSources`:
    all three without the flag, and None where the launch arguments can't be read for sure, or the flag
    holds a value Claude Code doesn't take."""
    return settings.given_sources(*_launch())


def _source(base: Path) -> str:
    """The settings source that loads the start skills and commands in the `.claude` folder or config folder `base`."""
    return "user" if base == store.claude_home() else "project"


MANAGED_FLAGS = ("--managed-settings", "--managed-settings-in-initialize")


def _loads_from() -> frozenset[str]:
    """Where Claude Code surely loads start skills and commands from: "user" for the personal folders, and "project" for
    the start folder's chain, a worktree's main checkout and the `--add-dir` folders (measured on 2.1.351 and 2.1.352:
    `--setting-sources` without "project" loads none of them, and no nested one either). None of them where a managed
    setting may lock skills to plugins."""
    def find() -> frozenset[str]:
        sources = _sources()
        # A host passes managed settings here, a lock to plugins included, which the router doesn't read.
        hosted = any(option in MANAGED_FLAGS for option, _ in _launch()[1])
        if sources is None or hosted or not settings.custom_skills_on():
            return frozenset()
        return sources & {"user", "project"}
    return cfg._kept(("loads from", os.environ.get("CLAUDE_PID")), find)


DOUBTS = {
    "sources": "this session may not load it: its launch arguments can't be read for sure, "
               "`--setting-sources` leaves its source out, or a managed setting, one a --managed-settings or "
               "--managed-settings-in-initialize launch option passes included, may limit skills to plugins",
    "added": "Claude Code may skip an --add-dir folder's skill or command where the folder isn't trusted, as outside a -p "
             "session, or lies in a connector-downloads folder",
    "file": "it isn't a regular file Claude Code surely reads",
    "link": "it or its skill folder is a link, which the router doesn't follow on Windows",
    "device": "it or its skill folder is a link that leads into /dev, /proc or /sys, which the router doesn't follow",
    "hops": f"it or its skill folder is a link that leads through more than {LINK_HOPS} links or to no file, which the "
            f"router doesn't follow",
    "moved": "it or its skill folder is a link whose target moved while the router read it",
    "alias": "Claude Code drops a frontmatter with many YAML aliases or over 64 KB, and the router can't tell this one is "
             "inside both limits",
    "paths": "its `paths` key keeps it back until Claude Code works on a matching file",
    "listing": "the router can't match the skill listing's line for it to the file, so it can't tell whether its `paths` "
               "key lets it in (a line the listing cut short, a frontmatter shape the router doesn't read, or a file "
               "changed since the listing)",
    "twin": "another entry in a folder Claude Code reads at the start leads to the same file, and Claude Code loads a file "
            "once, under the name it meets first",
    "changed": "a skills or commands folder Claude Code read at the start changed since",
    "synced": "the account may sync a skill of that name, or Claude Code reserves it for synced skills",
}


def _linked_path(path: Path) -> bool:
    try:
        info = os.lstat(path)
    except (OSError, ValueError):
        return True
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_reparse_tag", 0))


def _offered(path: Path, skill: bool, active: bool = False) -> str:
    """Why Claude Code may not offer a start skill or command file by its own name though it is there, or "", as a key
    of DOUBTS: it isn't a regular file, it or its skill folder is a link `_followed` doesn't clear, its frontmatter may
    hold a YAML alias (one with too many, or over 64 KB, is dropped; this reader doesn't read past 24 KB), or a skill's
    may hold `paths`, unless `active` says the transcript shows it offered. A command's `paths`, or a command folder's
    SKILL.md's, keeps nothing back (measured on 2.1.351 and 2.1.352)."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return "file"
    except (OSError, ValueError):
        return "file"
    if _linked_path(path) or path.name == "SKILL.md" and _linked_path(path.parent):
        doubt = _followed(path) if LINKS_FOLLOWED else "link"
        if doubt:
            return doubt
    info = _read(path)
    return "alias" if info["aliased"] else "paths" if skill and info["conditional"] and not active else ""


def _followed(path: Path) -> str:
    """"" where a start file reached through a link is the one Claude Code read at the start, else the DOUBTS key.
    Each link on the way must lead on, in LINK_HOPS or fewer, to the regular file the system opens, outside DEVICES.
    Since the start no such link may have moved and the file may not have changed. No folder above the file or a link
    may have been renamed or made in place, up to the root or a folder the start recorded on the way. Measured on
    2.1.351 and 2.1.352: Claude Code ran a copy reached through a skill folder, file, skills folder, relative or chained
    link over a nested one, dropped a dangling link and one to /dev/null, and read an edit through a link as a plain
    file's."""
    walked = _walk_links(str(path) if path.is_absolute() else os.path.join(os.getcwd(), path))
    if walked is None:
        return "hops"
    real, links = walked
    if any(real == top or real.startswith(top + "/") for top in DEVICES):
        return "device"
    try:
        mine, opened = os.lstat(real), os.stat(path)
    except (OSError, ValueError):
        return "moved"
    if not stat.S_ISREG(mine.st_mode) or (mine.st_dev, mine.st_ino) != (opened.st_dev, opened.st_ino):
        return "moved"
    began = launch.started(os.environ.get("CLAUDE_PID"))
    if began is None:  # as elsewhere in the lookup, nothing counts as changed
        return ""
    since = _since_read(path.parent, began)
    moved = next((link for link in links if agents._since(Path(link), since)), None)
    moved = moved or (real if _moved(real, since) else None)
    if moved is None:
        anchors, seen = _anchors(path), set()
        moved = next((folder for entry in (*links, real) if (folder := _swapped(entry, since, anchors, seen))), None)
    return "" if moved is None else _Changed(Path(moved))


def _walk_links(path: str) -> tuple[str, list[str]] | None:
    """Where the absolute `path` leads, with no link left on it, and each link on the way at the path it sits at; None
    where a link dangles or more than LINK_HOPS lie on the way, as in a loop."""
    todo, real, links = deque(path.split("/")), "/", []
    while todo:
        part = todo.popleft()
        if part in ("", "."):
            continue
        if part == "..":
            real = os.path.dirname(real)
            continue
        step = os.path.join(real, part)
        try:
            if not stat.S_ISLNK(os.lstat(step).st_mode):
                real = step
                continue
            target = os.readlink(step)
        except (OSError, ValueError):
            return None
        if len(links) >= LINK_HOPS:
            return None
        links.append(step)
        real = "/" if target.startswith("/") else real
        todo.extendleft(reversed(target.split("/")))
    return real, links


def _anchors(path: Path) -> set:
    """The folders the session start recorded on the way to `path` that are still the folders they were, by what each
    is: nothing above one of them changes what is below it."""
    text, found = str(path), set()
    for key, was in _held().items():
        if was is not None and text.startswith(key.rstrip("/") + "/") and agents.same_folder(key, was):
            try:
                info = os.stat(key)
            except (OSError, ValueError):
                continue
            found.add((info.st_dev, info.st_ino))
    return found


def _swapped(entry: str, since: float, anchors: set, seen: set[str]) -> str | None:
    """The first folder above `entry`, a path with no link on it, that may have been renamed or made in place since
    `since`, up to the root or a folder in `anchors`, else None. A rename sets the moved entry's status change time
    and its parent's write time, so either one older than `since` rules it out, as does a record of what it is."""
    folder, walked = os.path.dirname(entry), []
    late = lambda ns: _late(ns) >= since  # noqa: E731
    while folder not in seen:
        seen.add(folder)
        up = os.path.dirname(folder)
        if up == folder:
            return None
        try:
            own, above = os.lstat(folder), os.lstat(up)
        except (OSError, ValueError):
            return folder
        if (own.st_dev, own.st_ino) in anchors:
            return None
        walked.append((Path(folder), own))
        if late(own.st_ctime_ns) and late(_entries_moved(above)):
            if any(_proven(step, seen_as, None, late, anchors) for step, seen_as in walked):
                return None
            return folder
        folder = up
    return None


def _late(ns: int) -> float:
    """The latest a file time in nanoseconds can stand for, as `launch.changed_by` reads each time."""
    return ns / 1e9 + launch._coarse(ns) + launch._START_SLACK


def _entries(root: Path, kind: str) -> tuple[list[tuple[str, str, bool]], bool]:
    """Each skill or command file in a skills or commands folder with the name Claude Code gives it and whether a link
    leads to it from `root`, and whether the folder was listed whole. A commands folder is walked, as `q/deploy.md` is
    `q:deploy`."""
    def linked(entry: os.DirEntry) -> bool:
        try:
            return entry.is_symlink() or bool(getattr(entry, "is_junction", bool)())
        except OSError:
            return True

    def find() -> tuple[list[tuple[str, str, bool]], bool]:
        found: list[tuple[str, str, bool]] = []
        if not os.path.lexists(root):
            return found, True
        try:
            rooted = _through_link(root)
            if kind == "skills":
                with os.scandir(root) as listing:
                    for entry in listing:
                        if len(found) >= SCAN_ENTRIES:
                            return found, False
                        if _isdir(entry):
                            found.append((entry.name, os.path.join(entry.path, "SKILL.md"), rooted or linked(entry)))
                return found, True
            todo = [(str(root), "", rooted, 0)]
            while todo:
                top, prefix, through, depth = todo.pop()
                with os.scandir(top) as listing:
                    for entry in listing:
                        via = through or linked(entry)
                        if _isdir(entry):
                            if depth >= 8:
                                return found, False
                            todo.append((entry.path, f"{prefix}{entry.name}:", via, depth + 1))
                        elif entry.name.lower().endswith(".md"):
                            found.append((prefix + entry.name[:-3], entry.path, via))
                            if entry.name.lower() == "skill.md" and prefix:
                                found.append((prefix[:-1], entry.path, via))
                        if len(found) > SCAN_ENTRIES:
                            return found, False
        except (OSError, ValueError):
            return found, False
        return found, True
    return cfg._kept(("entries", root, kind), find)


def _through_link(path: Path | str) -> bool:
    """Whether a link lies anywhere on `path`, so another path may lead to the same file."""
    try:
        return os.path.realpath(path) != os.path.abspath(path)
    except (OSError, ValueError):
        return True


def _start_roots(project: Path, rank: int) -> list[tuple[Path, str]]:
    """The skills and commands folders Claude Code reads at the start up to `rank`, in its order: managed (0), personal
    (1), the start folder's chain and a worktree's main checkout (2), and `--add-dir` and listed folders (3)."""
    def find() -> list[tuple[Path, str]]:
        managed = [Path(settings.MANAGED_SETTINGS[0]).parent / ".claude"] if settings.MANAGED_SETTINGS else []
        chain = cfg.launch_folders()
        mains = [main / ".claude" for folder in chain if (main := cfg.main_checkout(folder))]
        ranks = [managed, [store.claude_home()], [*(folder / ".claude" for folder in chain), *mains],
                 [folder / ".claude" for folder in (*added_folders(project), *_beside(project, True)[:LISTED_DIRS])]]
        bases = dict.fromkeys(base for bases in ranks[:rank + 1] for base in bases)
        return [(base / kind, kind) for base in bases for kind in ("skills", "commands")]
    return cfg._kept(("start roots", project, rank, os.environ.get("CLAUDE_PROJECT_DIR")), find)


class _Changed(str):
    """The "changed" key of DOUBTS, with what changed."""

    def __new__(cls, folder: Path) -> _Changed:
        made = super().__new__(cls, "changed")
        made.folder = folder
        return made


def _alone(path: Path, name: str, roots: list[tuple[Path, str]], began: float | None) -> str:
    """"" where no entry of another name in `roots` leads to the same file as `path` and none of them changed since the
    start, else the DOUBTS key. Claude Code loads one file once, under the name it meets first, so a link from a folder it
    reads earlier, or from earlier in the same folder, drops `path`'s name (measured on 2.1.351 and 2.1.352); a link gone
    since may have dropped it then. A hard link counts too, though Claude Code keeps both. With no start time nothing
    counts as changed, as elsewhere in the lookup."""
    try:
        own = os.stat(path)
    except (OSError, ValueError):
        return "file"
    if own.st_nlink > 1:  # a hard link elsewhere, which no listing below can rule out cheaply
        return "twin"
    every = _through_link(path)
    for root, kind in roots:
        entries, whole = _entries(root, kind)
        if not whole:
            return "twin"
        top = _top_of(root, None)
        subs = {os.path.dirname(file) for _, file, _ in entries} - {str(root)} if kind == "commands" else set()
        # A link made or taken away changes the times of the folder that holds it.
        step = next((step for folder in (root, *map(Path, subs))
                     if (step := _stirred(folder, kind, (), top, began)[0]) is not None), None) if began is not None else None
        if step is not None:
            return _Changed(step)
        for other, file, via in entries:
            # Only a link can lead elsewhere: a skill folder or command reached through one, or a SKILL.md that is one.
            if other == name or file == str(path) or not (every or via or kind == "skills" and os.path.islink(file)):
                continue
            try:
                info = os.stat(file)
            except (OSError, ValueError):
                continue
            if (info.st_dev, info.st_ino) == (own.st_dev, own.st_ino):
                return "twin"
    return ""


def _sure_source(base: Path, path: Path, name: str, skill: bool, project: Path, active: bool = False) -> str:
    """"" where Claude Code surely offers the start skill or command file at `path`, in the `.claude` folder or config
    folder `base`, by `name`, else the DOUBTS key of why it may not. `active` says the transcript shows its `paths`
    active."""
    return cfg._kept(("sure source", base, path, name, skill, project, active),
                     lambda: _sure(base, path, name, skill, project, active))


def _sure(base: Path, path: Path, name: str, skill: bool, project: Path, active: bool = False) -> str:
    home, (added, sure) = store.claude_home(), _added(project)
    if _source(base) not in _loads_from():
        return "sources"
    rank = 1 if base == home else 3 if base.parent in added or base.parent in _beside(project, True) else 2
    if base.parent in added:
        printed = _over_input()[0] or any(option == "--print" for option, _ in _launch()[1])
        if not sure or not printed or any(part.lower() == "connector-downloads" for part in base.parent.parts):
            return "added"
    leaf = name.rpartition(":")[2]
    if base == home and name == "synced" or any(os.path.lexists(bucket / leaf) for bucket in _synced(_Search())):
        return "synced"
    return _offered(path, skill, active) or _alone(path, name, _start_roots(project, rank),
                                                   launch.started(os.environ.get("CLAUDE_PID")))


def _plugin_sure(root: Path, path: Path, project: Path) -> str:
    """`_offered` for a plugin's skill or command file, and whether another loaded plugin's skill or command leads to the
    same file: Claude Code loads it once, in the plugin it reads first (measured on 2.1.351 and 2.1.352). A plugin's
    `paths` keeps nothing back, and a start skill that leads to the same file drops neither."""
    try:
        own = os.stat(path)
        if not stat.S_ISREG(own.st_mode):
            return "file"
    except (OSError, ValueError):
        return "file"
    if _read(path)["aliased"]:
        return "alias"
    every = own.st_nlink > 1 or _through_link(path)
    for other, _ in _every_plugin(True, project):
        for folder, kind in ((other / "skills", "skills"), (other / "commands", "commands")):
            entries, whole = _entries(folder, kind)
            if not whole:
                return "twin"
            for _, file, via in entries:
                if file == str(path) or not (every or via or kind == "skills" and os.path.islink(file)):
                    continue
                try:
                    info = os.stat(file)
                except (OSError, ValueError):
                    continue
                if (info.st_dev, info.st_ino) == (own.st_dev, own.st_ino):
                    return "twin"
    return ""


def _exact(folder: Path, entry: str) -> bool:
    """Whether `folder` holds `entry` in that case."""
    try:
        return entry in os.listdir(folder)
    except (OSError, ValueError):
        return False


def _settled(name: str, project: Path, commands: bool, added: bool = False) -> bool:
    """Whether what Claude Code runs for the name is a project or personal skill folder, with `commands` a project
    command file, or with `added` an `--add-dir` folder's skill folder, of exactly the name, read at the start, with
    nothing changed since in its folder or in one ranked above it: then no plugin's skill of that `name` runs, and
    without `added` no added folder's. Claude Code runs a managed skill over a
    personal one, a personal one over a project's, any of them over an added folder's, and any skill over a command
    (skills.md, "Resolve skills that share a name"). Measured on 2.1.351 and 2.1.352, an `--add-dir` folder's skill also
    runs over a project's command; a listed folder's wasn't probed. A plugin's skill or command
    never ran over an `--add-dir` folder's skill (measured on 2.1.351, 2.1.352 and 2.1.354). A managed skill or command
    and a listed folder's skill are unprobed, and no doc ranks a personal command, so none of them settles."""
    began = launch.started(os.environ.get("CLAUDE_PID"))
    if not _safe(name) or began is None:
        return False
    home = store.claude_home()
    # The start folder's chain: a folder a `cd` or `/cd` reached ranks below it (measured on 2.1.351 and 2.1.352).
    projects = [folder / ".claude" for folder in cfg.launch_folders()]
    managed = [Path(settings.MANAGED_SETTINGS[0]).parent / ".claude"] if settings.MANAGED_SETTINGS else []
    beside = _beside(project, True)[:LISTED_DIRS]
    ranks = [[(base, False) for base in managed], [(home, True)], [(base, True) for base in projects],
             [(folder / ".claude", settles) for folders, settles in ((added_folders(project), added), (beside, False))
              for folder in folders]]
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
                       and not _sure_source(base, base / kind / file, name, kind == "skills", project)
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


_RETRY_PRONE = agents._Lazy(r"^(?:model|agent|name):[^\n]*?(?:[{}\[\]*&#!|>%@`]|: )", re.M)
# A line whose key may be `paths`, in any case: a skill with one waits for a matching file. And a `*` where a YAML
# alias may start: Claude Code drops a frontmatter with too many (120 ran, 1000 didn't), and anchors alone are fine.
_PATHS_KEY = agents._Lazy(agents._MAYBE_KEY % "paths", re.M | re.I)
_ALIAS = agents._Lazy(r"\*[^\s,\[\]{}]")
# A line whose key may be `disable-model-invocation`: a Skill call passes over such a copy to a bundled skill of its name.
_MANUAL_KEY = agents._Lazy(agents._MAYBE_KEY % "disable-model-invocation", re.M | re.I)
_HIDDEN_KEY = agents._Lazy(agents._MAYBE_KEY % "user-invocable", re.M | re.I)


def _conditional(text: str) -> bool:
    return "paths" in text.lower() and bool(_PATHS_KEY.search(text))


_ONE_LINE = agents._Lazy(r"""[\w-]+:(?: +(?:"[^"\\]*"|'[^']*'|[\w./~(][^:#]*))? *""")
_BLOCK_KEY = agents._Lazy(r"[\w-]+: +[|>][+-]? *")
_ODD_BREAK = agents._Lazy("\r(?!\n)|[\t\v\f\x85\u2028\u2029]")


def _outside_blocks(text: str) -> str:
    """The frontmatter less the text of its `|` and `>` values, as far as each line before is one key and its value, so
    no quote or bracket is open where a value starts. From the first other line on it is given whole."""
    if _ODD_BREAK.search(text):
        return text
    lines, kept, at = text.replace("\r\n", "\n").split("\n"), [], 0
    while at < len(lines):
        block = _BLOCK_KEY.fullmatch(lines[at])
        if not block and lines[at] and not _ONE_LINE.fullmatch(lines[at]):
            break
        kept.append(lines[at])
        at += 1
        first = next((line for line in lines[at:] if line.strip()), "") if block else ""
        indent = " " * (len(first) - len(first.lstrip(" ")))
        while indent and at < len(lines) and (lines[at].startswith(indent) or not lines[at]):
            at += 1
    return "\n".join(kept + lines[at:])


def _aliased(text: str) -> bool:
    """Whether a `*` may start a YAML node: at a line's start, after `[`, `{` or `,`, or after `:`, `-` or `?` and a blank."""
    text = _outside_blocks(text) if "*" in text else text
    for match in _ALIAS.finditer(text) if "*" in text else ():
        at = before = match.start()
        while before and text[before - 1] in " \t":
            before -= 1
        mark = text[before - 1] if before else "\n"
        if mark in "\r\n[{," or mark in ":-?" and before < at:
            return True
    return False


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
              "name_sure": False, "conditional": True, "aliased": True, "manual": True, "paths": False}
    if raw is None:
        return unsure
    head = raw.decode("utf-8", "replace").removeprefix("\ufeff")
    if not agents._OPEN.match(head):
        return {**unsure, "sure": True, "name_sure": True, "conditional": False, "aliased": False, "manual": False}
    text = agents.frontmatter(head)
    if text is None:  # Claude Code reads a short file with no close as plain text
        sure = len(raw) < agents.HEAD_BYTES
        return {**unsure, "sure": sure, "name_sure": sure, "conditional": not sure, "aliased": not sure, "manual": not sure}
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
            "name_sure": n and plain, "conditional": not plain or _conditional(text), "aliased": _aliased(text),
            "manual": not plain or bool(_MANUAL_KEY.search(text)), "paths": _conditional(text)}
