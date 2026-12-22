"""The mod path: hooks/router.ts forwards engine events here and applies each answer; every call fails open, since cli.py
swallows handler errors."""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import TYPE_CHECKING

from . import ladder, settings, store
from . import config as cfg

if TYPE_CHECKING:
    from .router import Facts

# hooks/router.ts writes an empty file here per Agent call it routes at spawn, and `<id>.moved` for one a later mod moved
MARKS = "mod-calls"
MARK_KEPT = 86400
_PLAIN_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


def _marks() -> Path:
    return store.data_dir() / MARKS


def _take(tool_use_id: object, suffix: str = "") -> bool:
    """Whether the mark is there, taken so it answers one call; the id names a file, so only a plain one is looked up."""
    if not isinstance(tool_use_id, str) or not _PLAIN_ID.fullmatch(tool_use_id):
        return False
    mark = _marks() / f"{tool_use_id}{suffix}"
    try:
        mark.unlink()
    except FileNotFoundError:
        return False
    except OSError:
        try:
            return mark.is_file()
        except OSError:  # the folder can't be read either
            return False
    return True


def routes(tool_use_id: object) -> bool:
    """Whether the mod's tool.call hook marked this Agent call, so its spawn hook routes it."""
    return _take(tool_use_id)


def moved(tool_use_id: object) -> bool:
    """Whether a mod later in the chain moved this call's spawn to another family than the one this mod sent."""
    return _take(tool_use_id, ".moved")


def _sweep() -> None:
    """Marks no settings hook took: the call never reached PreToolUse, such as one another mod refused."""
    try:
        marks = list(_marks().iterdir())
    except OSError:
        return
    for mark in marks:
        try:
            if time.time() - mark.stat().st_mtime > MARK_KEPT:
                mark.unlink()
        except OSError:
            pass


OK = {"ok": True}  # the launcher answers nothing when no Python runs, so this tells the mod the runtime ran


def start(hook_input: dict) -> dict:
    """A session started, or a /clear began one: keep the settings layers the mod read, and clear old marks."""
    from . import allowlist, session
    allowlist.remember(hook_input.get("session_id"), hook_input.get("settings"))
    session.note_mod(hook_input.get("session_id"))
    _sweep()
    return OK


def spawn(hook_input: dict) -> dict | None:
    """The model and effort for one agent about to start, or None to leave the call as it is."""
    # session.start doesn't fire after /clear, so a spawn may be the first to bring this session's layers.
    from . import allowlist, router
    from . import spawn as procedure
    allowlist.remember(hook_input.get("session_id"), hook_input.get("settings"))
    # The spawn procedure reads agent_id as "the call comes from inside a subagent".
    snap = settings.Snapshot(hook_input)
    spawned = procedure.decide({**hook_input, "agent_id": hook_input.get("parent_agent_id")}, snap)
    decision = spawned.decision
    newest = _newest(snap, decision, spawned.facts)
    sent = procedure.exact(snap, decision) or _wide(snap, decision, hook_input.get("parent_model")) or newest
    procedure.record(spawned, "mod", sent)
    if decision["action"] == "deny":
        return {**OK, "deny": decision["reason"]}
    same = procedure.redo_note(decision)
    note = {"note": same} if same else {}  # the mod adds it to the Agent call's result, where Claude reads it
    # A null model alone means "keep the caller's", so a call that must go with none says so.
    drop = {"drop_model": True} if router.drops_model(decision, spawned.facts.tool_input) else {}
    if decision["action"] != "rewrite" and not newest and not drop:
        return {**OK, **note} if note else None
    return {"model": sent or decision["model"], "effort": decision["effort"], "reason": decision["reason"], **note,
            **drop}


def hold(hook_input: dict) -> dict:
    """What a subagent request outside the limits goes out on: the first of the mod's `tiers` that runs here between `max` and
    `min`, as a name Claude Code takes in `turn.step`, or `nowhere`."""
    snap, tiers = settings.Snapshot(hook_input), hook_input.get("tiers")
    known = [t for t in tiers if isinstance(t, str) and t in snap.registry.models] if isinstance(tiers, list) else []
    cap, floor = (v if isinstance(v, str) and v in snap.registry.models else None for v in map(hook_input.get, ("max", "min")))
    name = next((found for t in known for found in [snap.step_name(t, cap, floor)] if found), None)
    return {**OK, "model": name} if name else {**OK, "nowhere": True}


def _wide(snap: settings.Snapshot, decision: dict, parent: object) -> str | None:
    """The parent's own [1m] model when the pick is its family and the lists permit it, so a written family alias doesn't
    take the 1M window away (model-config.md, Model aliases)."""
    reg, model = snap.registry, decision["model"]
    if (decision["action"] != "rewrite" or not model or not isinstance(parent, str) or not parent.lower().endswith("[1m]")
            or reg.family(parent) != model):
        return None
    return parent if snap.allowed.lists_permit(reg, model, parent) and snap.health.healthy(parent) else None


def _newest(snap: settings.Snapshot, decision: dict, facts: Facts) -> str | None:
    """The newest full ID to send in place of the family alias on a provider whose alias lags; only agent.spawn takes a
    full ID. This plugin's implementer runs on its file's family by the router's choice, unless the call named one, and a full
    ID the agent's file or CLAUDE_CODE_SUBAGENT_MODEL names never ran on the alias."""
    from . import spawn as procedure
    if decision["action"] == "deny" or not decision["model"] or decision["version"] and (
            decision["action"] != "rewrite" or procedure.exact(snap, decision)):
        return None
    model, named = decision["model"], facts.tool_input.get("model")
    asked = (facts.definition or {}).get("model") or snap.options.subagent_model
    own = model == decision["was"] and bool(named or decision["agent"] != f"{cfg.PLUGIN_NAME}:implementer"
                                            and not cfg.version(str(asked), model))
    return snap.newest_id(model, own=own)


def status(hook_input: dict) -> dict:
    """The status line and the /model-router reply, after any `routing` switch and the latest request's `setup`."""
    from . import report, session
    session_id, asked = hook_input.get("session_id"), {"on": "auto", "off": "off"}.get(str(hook_input.get("routing")))
    if asked:
        settings.switch(session_id, asked)
    setup = hook_input.get("setup")
    snap = settings.Snapshot(hook_input)
    if isinstance(setup, dict):
        session.observe(snap, setup.get("model"), setup.get("effort"))
    shown = report.status(snap)
    return {**OK, **shown, "routing": snap.options.mode == "auto", "view": report.view(snap),
            **({"reply": report.switched(snap, asked)} if asked else {})}


def check(hook_input: dict) -> dict:
    """The session check's question for the model the session started on, or OK alone to ask nothing."""
    # A session that runs as an agent got its model from whoever started it, a team's lead for one.
    from . import session
    if hook_input.get("agent_type"):
        return OK
    return {**OK, **session.check(settings.Snapshot(hook_input), hook_input.get("model"), hook_input.get("locked") is True)}


def end(hook_input: dict) -> dict:
    settings.forget(hook_input.get("session_id"))
    return OK


def usage(hook_input: dict) -> dict:
    """One ledger row per subagent turn, with the figures Claude Code keeps for that agent."""
    from . import ledger
    agent, ran = hook_input.get("subagent_type"), hook_input.get("ran")
    ledger.usage(hook_input.get("session_id"), hook_input.get("agent_id"), agent if isinstance(agent, str) and agent else None,
                 models=hook_input.get("models"), cost=hook_input.get("cost"),
                 subscription=hook_input.get("subscription") is True, turn=hook_input.get("usage"),
                 effort=ran.get("effort") if isinstance(ran, dict) else None)
    _ran(hook_input)
    return OK


def _ran(hook_input: dict) -> None:
    """Keep what the agent's last request carried as what its run ran at, the fact a redo climbs from."""
    from . import calls
    ran, spawn_id = hook_input.get("ran"), hook_input.get("tool_use_id")
    if not isinstance(ran, dict) or not isinstance(spawn_id, str) or not _PLAIN_ID.fullmatch(spawn_id):
        return
    reg = cfg.load(hook_input)
    model, effort = reg.family(ran.get("model")), ran.get("effort")
    if model not in reg.models or not (effort is None or effort in cfg.EFFORTS):
        return
    # No effort sent: the model takes none, so only a stronger model is a step up from it.
    run = {"level": ladder.rung(reg, model, effort).value, "model": model,
           **({"effort": effort} if effort else {"no_effort": True})}
    try:
        calls.observed(hook_input.get("session_id"), spawn_id, run)
    except OSError:
        pass
