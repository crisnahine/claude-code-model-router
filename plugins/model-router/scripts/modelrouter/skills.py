"""A skill with `context: fork` starts a subagent on its own `model`, or its agent's, and no Agent call carries either
(skills.md, Run skills in a subagent), so the hook on the Skill tool holds that model to the user's limits. It can only
refuse the call: a Skill call has no model to rewrite."""
from __future__ import annotations

import os
import re
import time
from collections import deque
from itertools import islice
from pathlib import Path

from . import agents, router, settings, spawn, store
from . import config as cfg

SCAN_DIRS = 20000  # folders walked below the repository for nested .claude/skills folders
SCAN_FILES = 1000  # skill files read to match a name
SCAN_ENTRIES = 5000  # entries read in one folder
SCAN_SECONDS = 2.0
_SKIP = ("node_modules", ".git")  # a skill in one of these is not searched
Found = tuple[Path, str]  # a skill file and where it comes from: "project", "user" or "plugin"


class _Search:
    """What one lookup may spend on folders, files and time; `cut` says it ran out of any."""

    def __init__(self) -> None:
        self.dirs, self.files, self.cut = SCAN_DIRS, SCAN_FILES, False
        self.until = time.monotonic() + SCAN_SECONDS

    def spend(self, what: str) -> bool:
        left = getattr(self, what)
        if left <= 0 or time.monotonic() > self.until:
            self.cut = True
            return False
        setattr(self, what, left - 1)
        return True


def guard(hook_input: dict, snap: settings.Snapshot) -> dict | None:
    """The PreToolUse answer for a Skill call: a refusal naming the skill's file where it forks a subagent onto a model
    outside the user's limits (or, with none set, a project's skill above the session's model), else nothing."""
    name = cfg.tool_input(hook_input).get("skill")
    return _check(name.strip().lstrip("/") if isinstance(name, str) else "", hook_input, snap)


def typed(hook_input: dict, snap: settings.Snapshot) -> dict | None:
    """The UserPromptExpansion answer for a command the user typed: a skill typed that way runs with no tool call, so no
    Skill hook sees it. It is blocked only where its fork runs outside the limits the user set; typing it is a choice the
    session's own model doesn't limit. The reason is shown to the user, so it speaks to them."""
    name = hook_input.get("command_name")
    if hook_input.get("expansion_type") != "slash_command" or not isinstance(name, str) \
            or not (snap.options.cap or snap.options.floor):
        return None
    out = _check(name.strip(), hook_input, snap)
    reason = ((out or {}).get("hookSpecificOutput") or {}).get("permissionDecisionReason")
    return {"decision": "block", "reason": _you(reason)} if reason else None


def _you(text: str) -> str:
    """A refusal written for the model, as the user reads it: "Ask the user to change X, or to change Y" becomes "Change X,
    or change Y", and what "the user set" is what you set."""
    text = re.sub(r"Ask the user to (\w)", lambda m: m.group(1).upper(), text)
    return text.replace(", or to ", ", or ").replace("the user set", "you set")


def _check(name: str, hook_input: dict, snap: settings.Snapshot) -> dict | None:
    options = snap.options
    if options.mode != "auto" or not name or len(name) > 400:
        return None
    limited = bool(options.cap or options.floor)
    reg, bound = snap.registry, None
    facts = router.Facts(agent=name, tool_input={}, usable=[], runs=snap.runs, moved_by=snap.moved_by)
    files, cut = _files(name, snap.project)
    for path, source in files:
        info = _read(path)
        shown = settings.shown(path, snap.project) if source == "project" else f"{path.parent.name}/{path.name}"
        if not info["sure"]:
            if limited:
                return _deny(f"the skill file {shown} can't be read here, so the router can't tell which model its subagent "
                             f"runs on, and {name} can't run. Ask the user to simplify the frontmatter of {shown}.")
            continue
        if not info["fork"]:
            continue
        if limited and snap.unread:
            return _deny(router.unread_line(snap.unread, f"the skill {name} can't run"))
        agent = info["agent"] or "general-purpose"
        definition = agents.find(agent, snap.project) or agents.unseen(agent)
        if agents.blind(definition):
            if limited:
                return _deny(f"the agent {agent} that the skill {name} forks to can't be found or read here, so the router "
                             f"can't tell which model it runs on, and {name} can't run. Ask the user to simplify the file "
                             f"of {agent}.")
            continue
        base = router.claude_code_runs(reg, info["model"], {"name": agent, **definition}, options.subagent_model,
                                       options.force, frozenset(), None, frozenset(), facts)
        if base == router.SESSION:
            parent = spawn.shared(hook_input, snap)[0]
            why = router.session_line(reg, facts, options, parent) if limited else ""
            if why:
                return _deny(f"the skill {name} forks a subagent that runs on the session's model, {why}, so it can't run. Ask "
                             f"the user to name a model or an agent in the skill ({shown}), or to change the session's model, "
                             "or max_tier or min_tier in /config.")
            continue
        if base not in reg.models:
            if limited:
                return _deny(f"the skill {name} forks a subagent on {cfg.plain(base, 'a model')}, which the registry can't "
                             f"place, so it can't be held to the max_tier or min_tier the user set and {name} can't run. "
                             f"Ask the user to change the model the skill or its agent names ({shown}).")
            continue
        where = router._bounds(reg, options, base)
        if not where and not limited and source == "project":
            bound = spawn.shared(hook_input, snap)[2] if bound is None else bound
            where = f"above the session's model ({bound}), the most a project's skill runs on with no max_tier set" \
                if bound and reg.stronger(base, bound) else ""
        if where:
            named = _named(info, definition, options)
            moved = router._moved_text(reg, facts, named)
            then = (", or to type /" + name + " to run it as written, which skips this check" if not limited else
                    " (a skill call has no model to raise)" if where.startswith("below") else "")
            return _deny(f"the skill {name} forks a subagent on {cfg.plain(named, None) or base if moved else base}{moved}, "
                         f"{where}, so it can't run. Ask the user to change the model the skill or its agent names "
                         f"({shown}), or max_tier or min_tier in /config{then}.")
    if cut and limited:
        return _deny(f"the search for the skill {name} stopped before it had looked in every folder, so the router can't tell "
                     f"whether it forks a subagent onto a model outside the max_tier or min_tier the user set, and {name} "
                     "can't run. Ask the user to start Claude Code in a smaller folder, or to change max_tier or min_tier "
                     "in /config.")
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


def _entries(folder: Path, search: _Search) -> list:
    """The entries of a folder, by name, at most SCAN_ENTRIES of them; none where it can't be listed."""
    try:
        with os.scandir(folder) as listing:
            found = list(islice(listing, SCAN_ENTRIES + 1))
    except OSError:
        return []
    if len(found) > SCAN_ENTRIES:
        search.cut, found = True, found[:SCAN_ENTRIES]
    return sorted(found, key=lambda e: e.name)


def _isdir(entry: os.DirEntry) -> bool:
    try:
        return entry.is_dir()
    except OSError:
        return False


def _same(a: str | None, b: str) -> bool:
    return (a or "").casefold() == b.casefold()


def _in_skills(root: Path, leaf: str, source: str, search: _Search) -> list[Found]:
    """The skill files in the folders of a skills folder whose folder name or `name` is `leaf`, or whose `name` this reader
    can't tell."""
    found = []
    for entry in _entries(root, search):
        path = Path(entry.path) / "SKILL.md"
        if not _isdir(entry) or not os.path.lexists(path):
            continue
        if _same(entry.name, leaf):
            found.append((path, source))
        elif search.spend("files"):
            info = _read(path)
            if not info["name_sure"] or _same(info["name"], leaf):
                found.append((path, source))
        else:
            break
    return found


def _in_commands(root: Path, below: list[str], leaf: str, source: str, search: _Search) -> list[Found]:
    """The command file `leaf`.md in a commands folder, or in the folder below it that `below` names."""
    folder = root.joinpath(*below) if all(map(_safe, below)) else None
    return [(Path(e.path), source) for e in _entries(folder, search) if _same(e.name, f"{leaf}.md") and not _isdir(e)] \
        if folder else []


def _nested(folders: list[Path], search: _Search) -> list[Path]:
    """The .claude/skills folders below the project's repository, which Claude Code loads once it works on a file there;
    none below a folder that is the user's home or a filesystem root."""
    top = [f for f in folders if not any(other in f.parents for other in folders)]
    try:
        home = Path.home().resolve()
    except (OSError, RuntimeError):
        home = None
    found, queue = [], deque(f for f in top if f != f.parent and f.resolve() != home)
    while queue:
        if not search.spend("dirs"):
            break
        folder = queue.popleft()
        for entry in _entries(folder, search):
            if not _isdir(entry) or entry.is_symlink():
                continue
            if entry.name == ".claude":
                found.append(Path(entry.path) / "skills")
            elif entry.name not in _SKIP:
                queue.append(Path(entry.path))
    return [p for p in found if p.parent.parent not in folders]


def _plugin_roots(only: str | None = None) -> list[Path]:
    """This plugin's folder and each installed plugin's from Claude Code's install record, or the one plugin `only` names."""
    roots = [cfg.PLUGIN_ROOT] if only in (None, cfg.PLUGIN_NAME) else []
    if only == cfg.PLUGIN_NAME:
        return roots
    record = store.load_dict(store.claude_home() / "plugins" / "installed_plugins.json").get("plugins")
    for key, installs in record.items() if isinstance(record, dict) else []:
        if only is not None and str(key).split("@")[0] != only:
            continue
        for install in installs if isinstance(installs, list) else [installs]:
            if isinstance(install, dict) and isinstance(install.get("installPath"), str):
                roots.append(Path(install["installPath"]))
    return list(dict.fromkeys(roots))


def _files(name: str, project: Path) -> tuple[list[Found], bool]:
    """Every file a skill or command called `name` may be, wherever Claude Code loads one from, by folder name or the name
    its frontmatter gives; and whether the search stopped short of looking everywhere."""
    search, found = _Search(), []
    *prefix, leaf = name.split(":")
    folders = cfg.project_folders(project)
    bases = [(f / ".claude", "project") for f in folders] + [(store.claude_home(), "user")]
    below = [segment for part in prefix for segment in part.split("/")]
    if not prefix:
        for base, source in bases:
            found += _in_skills(base / "skills", leaf, source, search)
            found += _in_commands(base / "commands", [], leaf, source, search)
        for skills in _nested(folders, search):
            found += _in_skills(skills, leaf, "project", search)
        for root in _plugin_roots():
            found += _in_skills(root / "skills", leaf, "plugin", search) + _in_commands(root / "commands", [], leaf, "plugin", search)
        return found, search.cut
    if "/" not in prefix[0]:  # a plugin's own skill or command
        for root in _plugin_roots(prefix[0]):
            found += (_in_skills(root / "skills", leaf, "plugin", search) if len(prefix) == 1 else []) \
                + _in_commands(root / "commands", below[1:], leaf, "plugin", search)
    if all(map(_safe, below)):
        for base, source in bases:
            found += _in_commands(base / "commands", below, leaf, source, search)
        for folder in folders:  # a skills folder below the folder, as `apps/web:deploy` names one
            found += _in_skills(folder.joinpath(*below) / ".claude" / "skills", leaf, "project", search)
    return found, search.cut


def _read(path: Path) -> dict:
    """What a skill file says about a fork, and whether this reader is sure of it (`sure`): not when the frontmatter has a
    shape this reader can't follow, or a `context`, `model` or `agent` it can't tell the value of."""
    raw = store.read_head(path, agents.HEAD_BYTES)
    unsure = {"fork": False, "model": None, "agent": None, "name": None, "sure": False, "name_sure": False}
    if raw is None:
        return unsure
    head = raw.decode("utf-8-sig", "replace")
    opener = agents._OPEN.match(head)
    if not opener:
        return {**unsure, "sure": True, "name_sure": True}
    block = agents._FRONTMATTER.match(head)
    if not block:
        # Claude Code closes at a `---` anywhere after the opener and reads a short file with none as plain text.
        sure = not (len(raw) >= agents.HEAD_BYTES or "---" in head[opener.end():])
        return {**unsure, "sure": sure, "name_sure": sure}
    text = block.group(1)
    (context, c), (model, m), (agent, a), (name, n) = (_scalar(text, key) for key in ("context", "model", "agent", "name"))
    plain = not agents._odd_shape(text)
    return {"fork": context == "fork", "model": None if (model or "").lower() == "inherit" else model, "agent": agent,
            "name": name, "sure": c and m and a and plain, "name_sure": n and plain}


def _scalar(text: str, key: str) -> tuple[str | None, bool]:
    """The frontmatter's `key` as a plain or quoted word on its own line, and whether this reader is sure of it: sure of
    no line whose key could be `key` (None), or of one `key:` line at the top level whose value is one word on that line."""
    lines = [line.rstrip("\r") for line in text.split("\n")]
    maybe = re.compile(r"""(?:[?{\[,-][ \t]*|[&!]\S*[ \t]+)*["']?%s["']?[ \t]*(?::|$)""" % re.escape(key))
    hits = [i for i, line in enumerate(lines) if maybe.match(line)]
    if not hits:
        return None, True
    first = next((line for line in lines if line.strip() and not line.lstrip().startswith("#")), "")
    if len(hits) > 1 or not lines[hits[0]].startswith(f"{key}:") or first[:1] in (" ", "\t"):
        return None, False
    below = next((line for line in lines[hits[0] + 1:] if line.strip() and not line.lstrip().startswith("#")), "")
    if below[:1] in (" ", "\t", "-"):  # the value goes on under the key
        return None, False
    value = agents._uncomment(lines[hits[0]][len(key) + 1:])
    if agents._NO_MODEL.fullmatch(value):
        return None, True
    if value[:1] in ("'", '"'):
        inner = value[1:-1]
        quoted = len(value) > 1 and value[-1] == value[0] and value[0] not in inner and "\\" not in inner
        return (inner, True) if quoted and inner and inner == inner.strip() else (None, False)
    return (value, True) if agents._PLAIN.fullmatch(value) and not agents._NOT_TEXT.fullmatch(value) else (None, False)
