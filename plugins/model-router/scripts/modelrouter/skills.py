"""A skill with `context: fork` starts a subagent on its own `model`, or its agent's, and no Agent call carries either
(skills.md, Run skills in a subagent), so the hook on the Skill tool holds that model to the user's limits. It can only
refuse the call: a Skill call has no model to rewrite."""
from __future__ import annotations

import os
import re
from pathlib import Path

from . import agents, router, settings, spawn, store
from . import config as cfg

_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}(?::[A-Za-z0-9._-]{1,100})?")
SCAN_DIRS = 100  # skill folders read to find a skill by the name its frontmatter gives
Found = tuple[Path, str]  # a skill file and where it comes from: "project", "user" or "plugin"


def guard(hook_input: dict, snap: settings.Snapshot) -> dict | None:
    """The PreToolUse answer for a Skill call: a refusal naming the skill's file where it forks a subagent onto a model
    outside the user's limits (or, with none set, a project's skill above the session's model), else nothing."""
    name = cfg.tool_input(hook_input).get("skill")
    options = snap.options
    name = name.strip().lstrip("/") if isinstance(name, str) else ""
    if options.mode != "auto" or not _NAME.fullmatch(name):
        return None
    limited = bool(options.cap or options.floor)
    reg, bound = snap.registry, None
    facts = router.Facts(agent=name, tool_input={}, usable=[], runs=snap.runs, moved_by=snap.moved_by)
    for path, source in _files(name, snap.project):
        info = _read(path)
        shown = settings.shown(path, snap.project) if source == "project" else f"{path.parent.name}/{path.name}"
        if not info["sure"]:
            if limited:
                return _deny(f"the skill file {shown} can't be read here, so the router can't tell which model its subagent "
                             f"runs on, and {name} can't run. Ask the user to simplify the frontmatter of {shown}.")
            continue
        if not info["fork"]:
            continue
        agent = info["agent"] or "general-purpose"
        definition = agents.find(agent, snap.project) or {"source": "builtin", "name": agent, "model": None}
        if agents.blind(definition):
            if limited:
                return _deny(f"the agent {agent} that the skill {name} forks to can't be read here, so the router can't tell "
                             f"which model it runs on, and {name} can't run. Ask the user to simplify the file of {agent}.")
            continue
        base = router.claude_code_runs(reg, info["model"], {"name": agent, **definition}, options.subagent_model,
                                       options.force, frozenset(), None, frozenset())
        ran = router.runs_as(reg, facts, base)
        if base == router.SESSION or not reg.family(base) or not ran:
            continue
        where = router._bounds(reg, options, ran)
        if not where and not limited and source == "project":
            bound = spawn.shared(hook_input, snap)[2] if bound is None else bound
            where = f"above the session's model ({bound}), the most a project's skill runs on with no max_tier set" \
                if bound and reg.stronger(ran, bound) else ""
        if where:
            return _deny(f"the skill {name} forks a subagent on {ran}{router._moved_text(reg, facts, base)}, {where}, so it "
                         f"can't run. Ask the user to change the model the skill or its agent names ({shown}), or max_tier "
                         "or min_tier in /config.")
    return None


def _deny(text: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": f"Model Router: {text}"}}


def _files(name: str, project: Path) -> list[Found]:
    """The files a skill called `name` may be, by folder name, else by the name its frontmatter gives."""
    if ":" in name:
        plugin, leaf = name.split(":", 1)
        roots = [cfg.PLUGIN_ROOT] if plugin == cfg.PLUGIN_NAME else agents.installed_roots(plugin)
        places = [(root / "skills", "plugin", True) for root in roots] + [(root / "commands", "plugin", False) for root in roots]
        name = leaf
    else:
        folders = [(f / ".claude", "project") for f in cfg.project_folders(project)] + [(store.claude_home(), "user")]
        places = [(base / "skills", source, True) for base, source in folders] + [(base / "commands", source, False)
                                                                                  for base, source in folders]
    found = [(root / name / "SKILL.md" if nested else root / f"{name}.md", source) for root, source, nested in places]
    found = [(path, source) for path, source in found if os.path.lexists(path)]
    if found:
        return found
    for root, source, nested in places:
        try:
            names = sorted(p for p in root.iterdir() if p.is_dir())[:SCAN_DIRS] if nested else []
        except OSError:
            continue
        for folder in names:
            path = folder / "SKILL.md"
            if os.path.lexists(path) and _read(path)["name"] == name:
                found.append((path, source))
    return found


def _read(path: Path) -> dict:
    """What a skill file says about a fork, and whether this reader is sure of it (`sure`): not when the frontmatter has a
    shape this reader can't follow, or a `context`, `model` or `agent` it can't tell the value of."""
    raw = store.read_head(path, agents.HEAD_BYTES)
    unsure = {"fork": False, "model": None, "agent": None, "name": None, "sure": False}
    if raw is None:
        return unsure
    head = raw.decode("utf-8-sig", "replace")
    opener = agents._OPEN.match(head)
    if not opener:
        return {**unsure, "sure": True}
    block = agents._FRONTMATTER.match(head)
    if not block:
        # Claude Code closes at a `---` anywhere after the opener and reads a short file with none as plain text.
        return {**unsure, "sure": not (len(raw) >= agents.HEAD_BYTES or "---" in head[opener.end():])}
    text = block.group(1)
    (context, c), (model, m), (agent, a), (name, _) = (_scalar(text, key) for key in ("context", "model", "agent", "name"))
    return {"fork": context == "fork", "model": None if (model or "").lower() == "inherit" else model, "agent": agent,
            "name": name, "sure": c and m and a and not agents._odd_shape(text)}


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
