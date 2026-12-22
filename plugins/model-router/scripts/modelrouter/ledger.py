"""The ledger: one writer per row kind, and a read of the rows."""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

from . import store
from .config import EFFORTS, HIDDEN, plain


def spawn(session_id: str | None, via: str, decision: router.Decision, kind: str | None = None,
          on_record: bool = True, fork: bool = False) -> None:
    """`fork`: a fork runs on its conversation's model unless a file named fork takes its place, so the row names the
    model sent, not one it ran on."""
    action = decision["action"]
    # Agent and model names come from agent files and settings a repository can ship, so a row keeps only plain ones.
    row = {"event": "spawn", "via": via, "session": session_id, "agent": plain(decision["agent"], HIDDEN),
           "action": action, "level": decision["level"],
           "model": None if action == "deny" else decision["model"] or decision["was"],
           "was": decision["was"], "effort": decision["effort"], "source": decision["source"],
           "escalated_from": decision["escalated_from"], "reason": decision["reason"]}
    if fork and action != "deny":
        row.update(model=None, sent=decision["model"])
    if kind is not None:
        row["kind"] = kind
    if decision.get("held"):
        row["held"] = decision["held"]
    if not on_record:
        row["on_record"] = False
    store.append_ledger(row)


def result(session_id: str | None, agent: str, asked: str | None, resolved_model: object, status: object,
           models_used: list[str] | None = None) -> None:
    store.append_ledger({"event": "result", "session": session_id, "agent": plain(agent, HIDDEN), "asked": asked,
                         "resolved_model": resolved_model, "status": status,
                         **({"models_used": models_used} if models_used else {})})


def ran_at(session_id: str | None, agent_id: object, agent: object, effort: object) -> None:
    """The effort an agent's last turn ran at, as Claude Code reports it when the agent stops: a variable or a skill's
    level can set it apart from the one the spawn row names. An effort the mod set on the requests isn't in it."""
    level = effort.get("level") if isinstance(effort, dict) else None
    if level not in EFFORTS or not isinstance(agent_id, str) or not agent_id or len(agent_id) > 128:
        return
    store.append_ledger({"event": "ran", "session": session_id, "agent_id": agent_id,
                         **({"agent": plain(agent, HIDDEN)} if isinstance(agent, str) and agent else {}), "effort": level})


def model_error(session_id: str | None, agent: object, model: str) -> None:
    store.append_ledger({"event": "model_error", "session": session_id, "agent": plain(agent, HIDDEN),
                         "model": plain(model, HIDDEN)})


def gate(session_id: str | None, kind: str) -> None:
    store.append_ledger({"event": "gate", "session": session_id, "kind": kind})


TOKENS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def _tokens(usage: dict) -> dict:
    return {"model": plain(usage["model"], HIDDEN), **{k: int(store.stamp(usage.get(k))) for k in TOKENS}}


def _usage(value: object) -> bool:
    return isinstance(value, dict) and isinstance(value.get("model"), str)


def usage(session_id: str | None, agent_id: object, agent: str | None, models: object = None, cost: object = None,
          subscription: bool = False, turn: object = None, effort: object = None) -> None:
    """One subagent turn's row; `models` and `cost` are Claude Code's running figures, so the newest row stands for all
    turns. `effort` is what the turn's last request carried."""
    if not isinstance(agent_id, str) or not agent_id or len(agent_id) > 128:
        return
    listed = [_tokens(m) for m in models if _usage(m)] if isinstance(models, list) else []
    cost = cost if isinstance(cost, dict) else {}
    usd = cost.get("usd")
    if listed or cost:
        row = {"models": listed, "running": True,
               "cost_usd": usd if store.is_number(usd) else None,
               **({"unknown_price": True} if cost.get("hasUnknownPrice") is True else {}),
               **({"subscription": True} if subscription else {})}
    elif _usage(turn):
        # Without models and cost, `turn` is that turn's tokens alone (a workflow agent's, or of an agent Claude Code does
        # not list), so the row is not a running total.
        row = {"models": [_tokens(turn)]}
    else:
        return
    store.append_ledger({"event": "usage", "session": session_id, "agent_id": agent_id,
                         **({"agent": plain(agent, HIDDEN)} if agent else {}), **row, **({"effort": effort} if effort in EFFORTS else {})})


def read(days: int | None = None, path: Path | None = None, session: str | None = None,
         event: str | None = None) -> list[dict]:
    """The rows of the last `days` days, or all; with `session` or `event`, only that session's or that event's."""
    rows: list[dict] = []
    # Only a line holding the session's id and the event is parsed: the status line reads the ledger after every spawn.
    marks = [f'"{key}": {json.dumps(value)}' for key, value in (("session", session), ("event", event)) if value]
    cutoff = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=days) if days else None
    try:
        lines = (path or store.ledger_path()).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return rows
    for line in lines:
        if not all(mark in line for mark in marks):
            continue
        try:
            row = store.loads(line)
            if cutoff and _dt.datetime.fromisoformat(row["ts"]) < cutoff:
                continue
        except (KeyError, ValueError, TypeError):
            continue
        if isinstance(row, dict) and (not session or row.get("session") == session) and (not event or row.get("event") == event):
            rows.append(row)
    return rows


def since(days: int, path: Path | None = None) -> str | None:
    """The oldest row's `ts` when the ledger starts inside the last `days` days, so `read(days)` covers less than asked."""
    cutoff = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=days)
    try:
        with (path or store.ledger_path()).open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    ts = store.loads(line)["ts"]
                    return ts if _dt.datetime.fromisoformat(ts) > cutoff else None
                except (KeyError, ValueError, TypeError):
                    continue
    except OSError:
        pass
    return None
