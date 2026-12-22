"""The Agent call path when no mod routes the spawn: the `updatedInput` rewrite, its pending record, the refused-rewrite
guard and the one deny."""
from __future__ import annotations

from dataclasses import replace

from . import agents, ladder, session, settings, spawn, store, transcript
from . import config as cfg
from . import router

# A copy within this many seconds is a fan-out sibling when the transcript can't say which message each call is in.
REFUSED_AFTER = 5
# A copy later than this is a new call, not a re-issue: a denied rewrite's record gets no result to clear it.
REFUSED_WITHIN = 30 * 60
_TAIL = 256 * 1024


def route(hook_input: dict, snap: settings.Snapshot) -> dict | None:
    """The PreToolUse answer: the decision as the rewritten input and a note, or the one deny that holds the user's cap."""
    spawned = spawn.decide(hook_input, snap)
    held = router.fork_held(spawned.facts, snap.registry, snap.options) if spawned.decision["action"] != "deny" else None
    if held:
        spawned = replace(spawned, decision=held)
    session_id, decision = hook_input.get("session_id"), spawned.decision
    call = hook_input.get("tool_use_id")
    _guard(session_id, spawned, call, hook_input.get("transcript_path"))
    # The Agent tool's model takes only an alias, so an exact model is kept by leaving the call's own, and only where that
    # runs it: a rule's ID, or a project file Claude Code may not run as it is now, gets the alias.
    kept = spawn.kept(snap, decision, spawned.facts)
    changes = decision["action"] == "rewrite" and (decision["effort"] or not kept)
    writes = changes or router.drops_model(decision, cfg.tool_input(hook_input))
    if decision["action"] == "rewrite" and not writes:
        spawned = replace(spawned, decision={**decision, "action": "keep"})
    spawn.record(spawned, "fallback", kept)
    same = spawn.redo_note(decision)
    if writes:
        # A rewrite auto mode denies gets no result, so it stays pending and the next copy counts as refused.
        try:
            remember(session_id, spawned.key, decision, call)
        except OSError:
            pass
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "updatedInput": _rewritten_input(cfg.tool_input(hook_input), decision, kept),
            "additionalContext": _note(decision, kept) + (f" {same}" if same else "")}}
    if decision["action"] == "deny":
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": decision["reason"]}}
    if same:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": same}}
    return None


def remember(session_id: str | None, key: str, decision: router.Decision, call: object = None) -> None:
    """A rewrite waits here for its result."""
    pending = {"model": decision["model"] or decision["was"]}
    if isinstance(call, str) and call:
        pending["call"] = call
    store.mutate_entry("pending", session_id, lambda waiting: store.keep(waiting, key, pending))


def forget(session_id: str | None, key: str) -> None:
    """A result or an error came back, so the call's waiting rewrite was accepted."""
    if key in store.load_entry("pending", session_id):
        store.mutate_entry("pending", session_id, lambda waiting: waiting.pop(key, None), patient=True)


def refused(session_id: str | None, key: str, call: object = None, transcript_path: object = None) -> dict | None:
    """This call's pending rewrite when the call shows up again within REFUSED_WITHIN, so the rewrite didn't run."""
    rewrite = store.load_entry("pending", session_id).get(key)
    age = store.now() - store.stamp(rewrite.get("at")) if isinstance(rewrite, dict) else 0
    if isinstance(rewrite, dict) and age <= REFUSED_WITHIN and isinstance(call, str) and rewrite.get("call") not in (None, call):
        messages = transcript.rows(session.transcript_tail(transcript_path, _TAIL)).messages({rewrite["call"], call})
        if len(messages) == 2:  # Claude re-issues a refused call in a later message, and fans out within one
            return rewrite if messages[call] != messages[rewrite["call"]] else None
    # A copy within seconds either side is a fan-out sibling, so a clock stepped back can't pass it unrouted.
    # A far-ahead stamp still counts as refused, so a big jump back can't loop a rewrite.
    if not isinstance(rewrite, dict) or abs(age) < REFUSED_AFTER or age > REFUSED_WITHIN:
        return None
    return rewrite


def _guard(session_id: str | None, spawned: spawn.Spawn, call: object = None, transcript_path: object = None) -> None:
    """If this very call was rewritten before and came back with no result, pass it through unchanged (or deny it to hold
    the cap, the floor or the router's bound), since rewriting again could loop."""
    decision, reg, options = spawned.decision, spawned.snap.registry, spawned.snap.options
    if decision["action"] != "rewrite":
        return
    earlier = refused(session_id, spawned.key, call, transcript_path)
    if earlier is None:
        return
    # This copy runs no climb, and the first copy's row already names it.
    decision["escalated_from"] = None
    cap, floor, untouched, changed = options.cap, options.floor, decision["was"], bool(decision["model"])
    if changed and cap and reg.strength(untouched) > reg.strength(cap):
        decision.update(action="deny", reason=(
            f"Model Router: subagents are capped at {cap} by the user, and this call would run on "
            f"{untouched}. Re-issue it with model: \"{decision['model']}\"."))
        return
    if changed and (router.needs_model(spawned.facts, options, reg)
                    or agents.blind(spawned.facts.definition) and not spawned.facts.tool_input.get("model")):
        # Left as it is, the call runs on whatever model an agent file, the session or Claude Code picks.
        decision.update(action="deny", reason=(
            "Model Router: a call that names no model runs on whatever model its agent file or the session sets, which "
            "can be above what the user allows, so an unchanged call can't run. Re-issue it with model: "
            f"\"{decision['model']}\"."))
        return
    bound = decision["bound"]
    if changed and bound and untouched in reg.models and reg.models[untouched].trusted and reg.stronger(untouched, bound):
        decision.update(action="deny", reason=(
            f"Model Router: with no max_tier set, subagents run no stronger than {bound} unless the user's prompt "
            f"names a stronger model, and this call would run on {untouched}. Re-issue it with model: "
            f"\"{decision['model']}\"."))
        return
    if changed and floor and untouched and reg.stronger(floor, untouched) and not reg.stronger(floor, decision["model"]):
        decision.update(action="deny", reason=(
            f"Model Router: subagents run no weaker than {floor} by the user, and this call would run on "
            f"{untouched}. Re-issue it with model: \"{decision['model']}\"."))
        return
    # The route records what runs untouched, so a later redo climbs from that, not from the refused rewrite.
    ran_at = spawn.effort_at(None, untouched, spawned.facts, spawned.snap)
    decision.update(action="keep", model=None, effort=None, level=ladder.rung(reg, untouched, ran_at),
                    repeat_of=earlier.get("model"), no_step=False, no_model=False, reason=(
                        "this call was rewritten once and came back without having run, so it is passed through "
                        "unchanged"))
    if not changed:  # an effort-only rewrite: no repeat_of when `was` is unknown
        decision["source"] = None


def _rewritten_input(tool_input: dict, decision: router.Decision, kept: str | None = None) -> dict:
    """The whole call as it should run: Claude Code replaces the input, it doesn't merge."""
    updated = dict(tool_input)
    if router.sends_none(decision):
        updated.pop("model", None)
    elif decision.get("model") and not kept:
        updated["model"] = decision["model"]
    if decision.get("effort"):
        updated["effort"] = decision["effort"]
    return updated


def _note(decision: router.Decision, kept: str | None = None) -> str:
    """One line for Claude, delivered with the agent's result."""
    effort = f" at {decision['effort']} effort" if decision.get("effort") else ""
    if router.sends_none(decision):
        what = f"call to no model{effort}"
    elif decision.get("model") and not kept:
        what = f"model to {decision['model']}{effort}"
    else:
        what = f"effort to {decision['effort']}"
    return f"Model Router set this agent's {what} ({decision['reason']})."
