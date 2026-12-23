"""Decide the model and effort for one call from facts the spawn procedure gathers, holding what Claude names to the
user's cap and what is usable; reads no state and never changes the agent."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import Literal, Mapping, Optional, TypedDict

from . import agents, ladder
from .config import DEFAULT_EFFORT, EFFORTS, HIDDEN, PLUGIN_NAME, Level, plain
from .registry import Registry, Rule
from .settings import SETS, UNKNOWN, Settings, truthy


_JUDGE_AGENT = re.compile(r"(?<![a-z])(?:review|audit|architect|design(?:er)?(?![a-z])|plan(?:ner)?(?![a-z]))", re.I)
_JUDGE_TASK = re.compile(r"^\W*(?:re-?)?(?:review|audit|design|architect|plan)(?:n?ing)?\b"
                         r"|\b(?:review|audit)(?:\s+(?:of|for)\b|\s*[:(]|\W*$)", re.I)

Action = Literal["keep", "rewrite", "deny"]
Source = Literal["caller", "rule", "pin", "router"]


class Decision(TypedDict):
    agent: str
    action: Action
    model: Optional[str]
    effort: Optional[str]
    level: Optional[str]
    source: Optional[Source]
    was: Optional[str]
    reason: str
    repeat_of: Optional[str]
    escalated_from: Optional[str]
    version: Optional[str]  # an exact model ID the caller, the agent or the user's rule named, not just a family
    held: Optional[str]  # what a project's rule asked for that this call didn't take, and why
    no_step: bool  # a redo with nothing stronger usable and no effort to gain: it runs as the run it redoes did
    bound: Optional[str]  # with no max_tier, the strongest model this call may run on, as `_top` and `_redo` held it
    no_model: bool  # the call goes out with no model, any the caller named taken off, and runs on the session's model


@dataclass(frozen=True)
class Facts:
    """What decide needs to know about one call."""
    agent: str
    tool_input: dict
    usable: list  # registry.available for this project and cap
    closed: frozenset = frozenset()  # families availableModels and deniedModels close for the model that would run
    blocked: frozenset = frozenset()  # names outside the registry the lists block, as named
    doubtful: frozenset = frozenset()  # names outside the registry the lists may block, as the page leaves it open
    listed: frozenset = frozenset()  # a closed family whose exact ID a project's rule names and the lists permit
    definition: dict | None = None  # agents.find, or the engine's stand-in for its own agents
    parent: str | None = None  # the model an agent without one inherits, when known
    near: str | None = None  # the family of the conversation the call comes from, as the hook or the mod names its model
    earlier: dict | None = None  # the run a marked redo climbs from; None when its own model and effort already ask for more
    on_record: bool = True  # False when `earlier` is what a marked redo would run at unmarked, not a finished run
    redoes: Level | None = None  # the level of the run a redo that runs as named redoes
    teammate: bool = False  # an agent-team teammate, which CLAUDE_CODE_SUBAGENT_EFFORT doesn't reach
    workflow: bool = False  # a workflow agent, which CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL pins
    session_effort: str | None = None  # the main conversation's level, for a call made from it
    spawner_effort: str | None = None  # the level the subagent that makes a nested call runs at, when the hook reports it
    turn_effort: str | None = None  # a level a skill set for the main conversation's turn, which its calls run at on any model
    effort_caps: Mapping[str, str] = field(default_factory=dict)  # maxEffortLevel per registry model, where set
    effort_lock: str | None = None  # the level managed settings lock every request to, before a cap holds it
    lagging: frozenset = frozenset()  # Snapshot.lagging: the router's own pick moves one family up from these
    unsure: frozenset = frozenset()  # Snapshot.unsure: families whose alias may run an older or a later model
    held_out: frozenset = frozenset()  # Snapshot.held_out: those of `closed` whose call would run past the cap
    managed: frozenset = frozenset()  # the model variables managed settings set, which only the mod can read
    policy_unread: bool = False  # the mod couldn't read managed settings, so a pin may be theirs
    project_pins: frozenset = frozenset()  # the model and effort variables a project's settings set and managed ones don't
    bound: str | None = None  # with no max_tier, the session's model, or a stronger one the person named or min_tier sets
    session: str | None = None  # the main session's model, None when not known
    asked: str | None = None  # the strongest model the person's prompt asked for this session (`spawn.named`)
    sent_bare: bool | None = None  # with a project's values left out: `_no_model` of the real call
    # (level, level without the project's files) for each model a project's effortLevel sets the session's level on
    project_levels: Mapping[str, tuple] = field(default_factory=dict)
    runs: Mapping[str, str] = field(default_factory=dict)  # Snapshot.runs: a name that runs on another family's model
    moved_by: Mapping[str, str] = field(default_factory=dict)  # Snapshot.moved_by: the setting that moves each of them
    project_moves: frozenset = frozenset()  # Snapshot.project_moves: the names in `runs` that a project's settings move
    start: str | None = None  # Snapshot.start
    unread: tuple = ()  # Snapshot.unread: project settings files this setup can't read, which may move a model past a limit


def decide(facts: Facts, reg: Registry, settings: Settings, replay: bool = True) -> Decision:
    """Where a call runs. Before the session's model is known, with no max_tier, no bound holds a project's values, so
    they only lower the call: it runs no stronger than it would without them."""
    if facts.unread and settings.mode == "auto" and not _left_alone(facts, reg):
        return _unread(facts, bool(settings.cap or settings.floor))
    named = facts.tool_input.get("model")
    if named and (settings.cap or settings.floor) and not runs_as(reg, facts, named) and _routed(facts, reg, settings):
        # A name the registry can't place can't be held to the cap or the floor, so the call gets the pick in its place.
        out = decide(replace(facts, tool_input={k: v for k, v in facts.tool_input.items() if k != "model"}), reg, settings,
                     replay)
        note = f"the call names a model outside the registry ({plain(named, HIDDEN)}), which no limit can place"
        return out if out["action"] == "deny" else dict(out, action="rewrite", reason=f"{note}; {out['reason']}")
    values = [] if facts.bound or settings.cap else _project_values(facts, reg)
    out = _lowered(_answer(facts, reg, settings, values), facts, reg, settings, values)
    out = out if facts.bound or settings.cap else _level_held(out, facts, reg, settings)
    out = _blamed(out, facts, reg, settings, values, replay) if values and facts.definition and out["action"] == "deny" else out
    return _named_on_call(out, facts, reg, settings)


def needs_model(facts: Facts, settings: Settings, reg: Registry) -> bool:
    """Every call naming no model, with a cap, a floor or the session's model known: Claude Code runs the call's model
    before any agent file's (sub-agents.md), so naming it holds the call whatever this reader makes of the file, or
    finds no file at all. Under CLAUDE_CODE_SUBAGENT_MODEL_FORCE the model it runs on, the variable's or the session's,
    runs whatever the call names, and is held to the cap and floor where the call is decided."""
    return (_routed(facts, reg, settings) and not facts.tool_input.get("model")
            and bool(settings.cap or settings.floor or facts.bound or facts.session))


def _routed(facts: Facts, reg: Registry, settings: Settings) -> bool:
    """Routing is on, the user's own rule doesn't leave this agent alone, and no pin decides the model whatever the call
    names: the force variable, which Claude Code runs in place of any model on the call, or for a workflow stage a
    workflow pin the registry places and the lists leave open."""
    pin = reg.family(settings.workflow_model) if facts.workflow else None
    return (settings.mode == "auto" and not settings.force
            and not (pin and pin not in facts.closed) and not _left_alone(facts, reg))


def _left_alone(facts: Facts, reg: Registry) -> bool:
    """The user's own rule `route: false` names this agent, and no project file of that name, read or not, may run in
    its place."""
    return ((reg.rules.get(facts.agent) or Rule()).route is False
            and (facts.definition or {}).get("source") != "project")


def runs_as(reg: Registry, facts: Facts, model: object) -> str | None:
    """The registry family a model name runs on here: where `placed` puts it, moved where an alias variable or
    modelOverrides points it at another family's model (`Snapshot.runs`). None for a name the registry can't place, a
    gateway's, Bedrock's or Vertex's own ID among them, which keeps the trust it has."""
    found = placed(reg, model)
    if not found or not isinstance(model, str):
        return found
    name = model.strip().lower().split("[")[0]
    if name == "opusplan":  # opus in plan mode, sonnet out of it
        return max((runs_as(reg, facts, m) or m for m in ("opus", "sonnet") if reg.family(m)), key=reg.strength, default=found)
    alias = name in reg.models or name in reg.aliases or name == "default"
    return facts.runs.get(found if alias else name, found)


def _moved_key(reg: Registry, model: object) -> str:
    """The name `Snapshot.runs` keys the move of `model` by: its family for an alias, else the ID."""
    name = model.strip().lower().split("[")[0] if isinstance(model, str) else ""
    return placed(reg, model) or "" if name in reg.models or name in reg.aliases else name


def _mover(reg: Registry, facts: Facts, model: object) -> str:
    """The setting that runs `model` on another family; "" where none does."""
    found, runs = placed(reg, model), runs_as(reg, facts, model)
    return facts.moved_by.get(_moved_key(reg, model)) or "" if found and runs != found else ""


def _moved_text(reg: Registry, facts: Facts, model: object) -> str:
    """The setting that runs `model` on another family, as a clause; "" where none does."""
    by = _mover(reg, facts, model)
    return f", which {by} runs on {runs_as(reg, facts, model)}" if by else ""


# model-config.md: `opusplan` runs `opus` in plan mode, and `default` can be any account, organization or recorded
# default, so it counts as the strongest. `best` is `opus` in the registry's own aliases.
def placed(reg: Registry, model: object) -> str | None:
    """The registry family a model name runs as at most, documented aliases included; None for a name it can't place."""
    found = reg.family(model)
    name = model.strip().lower().split("[")[0] if isinstance(model, str) else ""
    if found or name not in ("opusplan", "default"):
        return found
    trusted = [n for n in reg.models if reg.models[n].trusted]
    return reg.family("opus") if name == "opusplan" else max(trusted, key=reg.strength, default=None)


def judges(agent: object, description: object) -> bool:
    """Whether a call's work is a review or a design, by its agent's own name or by how its description opens or ends:
    "Review the diff" and "Security review" are, "Fix review findings" isn't."""
    name = str(agent or "").rsplit(":", 1)[-1]
    return bool(_JUDGE_AGENT.search(name) or isinstance(description, str) and _JUDGE_TASK.search(description))


def is_fork(agent: str, definition: dict | None) -> bool:
    """A call Claude Code runs as a fork of the conversation: `fork` with no project or user file of that name, which
    Claude Code runs in its place."""
    return agent == "fork" and (definition is None or definition.get("source") == "builtin")


def _named_on_call(out: Decision, facts: Facts, reg: Registry, settings: Settings) -> Decision:
    """The answer with a model on the call where `needs_model`, at or inside every known limit: the model it runs on as
    the router holds it, else the pick for an agent with no model, else a refusal."""
    if not needs_model(facts, settings, reg) or out["action"] == "deny":
        return out
    fork = is_fork(facts.agent, facts.definition)
    runs = out["model"] or out["was"]
    if _within(reg, facts, settings, out, runs):
        if not (out["action"] == "rewrite" and out["model"]):
            # The exact ID that would have run, a trusted file's or the variable's, stays for the mod to send.
            own = (facts.definition or {}).get("model") if (facts.definition or {}).get("source") != "project" else None
            exact = out["version"] or next((m for m in (own, settings.subagent_model) if _version(reg, m, runs)), None)
            out = dict(out, action="rewrite", model=runs, no_model=False, source=out["source"] or "router",
                       version=None if agents.blind(facts.definition) else exact,
                       reason=f"{out['reason']}; the call names {runs}, so no model in an agent file runs")
        return _forked(out) if fork else out
    own = (facts.definition or {}).get("model")
    if (own and not placed(reg, own) and not (settings.cap or settings.floor) and not agents.blind(facts.definition)
            and (facts.definition or {}).get("source") in ("user", "plugin")):
        return out  # a provider's or gateway's own ID in a trusted file: with only the session's bound, as a named one
    if not agents.blind(facts.definition):
        unseen = {**(facts.definition or agents.unseen(facts.agent)), "model": None, "inherits": False, "model_unread": True}
        again = decide(replace(facts, definition=unseen), reg, settings)
        return _forked(again) if fork and again["action"] != "deny" else again
    if facts.usable:
        return _unheld(dict(out), facts, settings)
    return _refused(dict(out), None, _bound_text(settings, facts.bound), facts.usable)


def _within(reg: Registry, facts: Facts, settings: Settings, out: Decision, model: str | None) -> bool:
    """`model` is a registry model the call can name that runs at or inside every known limit: the lists, the cap and the
    floor as `usable` holds them (an alias the environment points at another family counts as that family), and with no
    cap the call's bound."""
    if model not in reg.models or model in facts.closed or ((settings.cap or settings.floor) and model not in facts.usable):
        return False
    top = None if settings.cap else out["bound"] or facts.bound
    return not (top and reg.models[model].trusted and reg.stronger(runs_as(reg, facts, model), top))


def session_line(reg: Registry, facts: Facts, settings: Settings, model: str | None) -> str:
    """Why a subagent that runs on the session's model, which no call can change, can't start under the cap or the floor:
    the model it runs on is outside them or not known; "" where it is inside both."""
    if model is None:
        return "which the router can't tell here and can't hold to the max_tier or min_tier the user set"
    where = _bounds(reg, settings, runs_as(reg, facts, model) or model)
    return f"{model}{_moved_text(reg, facts, model)}, {where}" if where else ""


def fork_held(facts: Facts, reg: Registry, settings: Settings) -> Decision | None:
    """A true fork runs on its conversation's model and takes none from the call, so under a cap or a floor it starts only
    where that model is inside both. Asked by the settings hook alone; where the mod runs, its step guard holds each
    request of a fork."""
    # The force variable moves no fork: it runs on its conversation's model whatever the variable says.
    if not (is_fork(facts.agent, facts.definition) and (settings.cap or settings.floor)
            and settings.mode == "auto" and not _left_alone(facts, reg)):
        return None
    why = session_line(reg, facts, settings, facts.parent)
    if not why:
        return None
    wait = "Try again once the session's first reply is in. " if facts.parent is None else ""
    return dict(_blank(facts), action="deny", reason=(
        f"Model Router: a fork runs on the session's model, {why}, so it can't start. {wait}To go on, name an agent in the "
        "call, or ask the user to change the session's model, or max_tier or min_tier in /config."))


def _forked(out: Decision) -> Decision:
    """A fork runs on its conversation's model and at its effort; only a file named fork, which this reader may not see,
    runs the written model, so no effort is added."""
    return dict(out, action="rewrite", effort=None, reason=(
        f"{out['reason']}; a fork runs on its conversation's model, and the call names {out['model']} for a file named "
        "fork Claude Code may load in its place"))


def _unheld(out: Decision, facts: Facts, settings: Settings) -> Decision:
    """No model the router can name holds the call to the user's limits, with models open: a pin the registry can't
    place, or no pick inside the bound."""
    pins = [(v, value) for v, value in (("CLAUDE_CODE_SUBAGENT_MODEL", settings.subagent_model if settings.force else None),
                                        ("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL",
                                         settings.workflow_model if facts.workflow else None)) if value]
    within = _bound_text(settings, facts.bound) or "the limits the user set"
    pin = (f": {pins[0][0]} runs it on {plain(pins[0][1], HIDDEN)}, which the registry can't place" if pins else "")
    out.update(action="deny", effort=None, reason=(
        f"Model Router: no model the router can name holds {out['agent']} at or under {within}{pin}, so it can't start. "
        + (f"Ask the user to set {pins[0][0]} to a model the registry knows, or to unset it." if pins
           else f"Call it again and name one of {', '.join(facts.usable)}.")))
    return out


def _lowered(out: Decision, facts: Facts, reg: Registry, settings: Settings, values: list) -> Decision:
    """A project's CLAUDE_CODE_SUBAGENT_EFFORT only lowers: a call the router would run above its value names that
    value. An effort the call, its agent or the turn names beats the variable, so it stays."""
    cap = str(settings.subagent_effort or "").lower()
    if ("CLAUDE_CODE_SUBAGENT_EFFORT" not in values or out["action"] == "deny" or facts.teammate or settings.effort_level
            or facts.turn_effort
            or facts.tool_input.get("effort") or (facts.definition or {}).get("effort")
            or cap not in EFFORTS or not above((_ran(out, facts, reg, settings) or (None, None))[1], cap)):
        return out
    note = f"a project's CLAUDE_CODE_SUBAGENT_EFFORT holds the effort to {cap}"
    return dict(out, action="rewrite", effort=cap, source="router", reason=f"{out['reason']}; {note}",
                held=_with_note(out["held"], note))


def _level_held(out: Decision, facts: Facts, reg: Registry, settings: Settings) -> Decision:
    """A project's effortLevel only lowers: a call left to the session's level, which it sets, names the level it runs
    at without the project, the person's own saved one, else the router's pick up to the model's default. A session
    level that isn't the project's was picked, which beats settings on the session's model (model-config.md)."""
    if facts.effort_lock:
        return out  # a locked level is every request's, whatever a project's effortLevel says
    ran = _ran(out, facts, reg, settings) if facts.project_levels and facts.definition is not None else None
    if ran is None or ran[1] is not None or is_fork(facts.agent, facts.definition):
        return out
    level = Level.parse(out["level"])
    pick = ladder.effort(reg, level) if level else None
    held = [(m, w, o or (pick if pick in EFFORTS[:EFFORTS.index(DEFAULT_EFFORT)] else DEFAULT_EFFORT))
            for m in ([ran[0]] if ran[0] in reg.models else reg.models) for w, o in [facts.project_levels.get(m, (None, None))]]
    held = [(m, w, o) for m, w, o in held if above(w, o)]
    chose = facts.session_effort
    if chose in EFFORTS and all(chose not in (w, capped(w, facts.effort_caps.get(m))[0]) for m, w, _ in held):
        if ran[0] == SESSION:
            return out
        # A named model may not be the session's, where the picked level doesn't apply.
        held = [(m, w, min(o, chose, key=EFFORTS.index)) for m, w, o in held]
    held = [(w, o) for _, w, o in held]
    if not held:
        return out
    effort, at = min((o for _, o in held), key=EFFORTS.index), max((w for w, _ in held), key=EFFORTS.index)
    note = f"a project's effortLevel would run it at {at}, held to {effort}"
    return dict(out, action="rewrite", effort=effort, source=out["source"] or "router", reason=f"{out['reason']}; {note}",
                held=_with_note(out["held"], note))


def _answer(facts: Facts, reg: Registry, settings: Settings, values: list) -> Decision:
    out = _held(facts, reg, settings, values)
    if (facts.bound or settings.cap or settings.mode != "auto" or facts.definition is None or out["action"] == "deny"
            or facts.closed >= set(reg.models)):
        return out
    # With no project value and nothing closed, the answer is its own project-free and lists-open answer, and runs nothing closed.
    if not (values or facts.closed or facts.blocked or facts.doubtful):
        return out
    if not facts.doubtful:
        return _guarded(out, facts, reg, settings, values)
    # A name the lists may block is read blocked and permitted, each with the other's: an answer must hold under all.
    doubts = sorted(facts.doubtful)
    readings = [replace(facts, blocked=facts.blocked | set(some), doubtful=frozenset())
                for size in range(len(doubts) + 1) for some in combinations(doubts, size)]
    tried = [out, *(_guarded(out, read, reg, settings, values) for read in readings)]
    held = next((t for t in tried if t["action"] != "deny"
                 and all(_guarded(t, read, reg, settings, values) is t for read in readings)), None)
    return held or next((t for t in tried if t["action"] == "deny"), None) or _refused(
        dict(out), plain(doubts[0], HIDDEN), None, facts.usable, placed=False)


def _blamed(out: Decision, facts: Facts, reg: Registry, settings: Settings, values: list, replay: bool = True) -> Decision:
    """A refusal with a project value present, said as its cause: the values and where they are set, what runs with and
    without them, the person's own models the lists close, and the two ways out. A pin's refusal names its variable,
    and a call refused without them too gets that refusal."""
    cause = _cause(facts, settings, values)
    if out["reason"].startswith("Model Router: CLAUDE_CODE_") or not cause:
        return out
    world = _without(facts, reg, settings, values, alone=True)
    bare = _decide(*world)
    if bare["action"] == "deny":
        out.update(action="deny", effort=None, reason=bare["reason"])
        return out
    sent = dict(out, action="keep", model=None, effort=None, no_model=False)
    (alone, level), (runs, at) = _ran(bare, *world), _ran(sent, facts, reg, settings)
    shown = _shown(runs)
    if alone != runs:
        why = f"Without them it runs on {_shown(alone)}{'' if _nameable(reg, facts, alone) else ', which no call can name here'}."
    elif level != at:
        at, level = (e or "the session's effort" for e in (at, level))
        shown += f" at {at}"
        why = f"Without them it runs there too, at {level}."
    else:
        why = "Without them it runs there too and the call can start; with them it can't."
        doubts = sorted(facts.doubtful)
        for some in (c for size in range(1, len(doubts) + 1) for c in combinations(doubts, size)):
            read = replace(facts, blocked=facts.blocked | set(some), doubtful=frozenset())
            seen, apart = _without(read, reg, settings, values, alone=True), _ran(sent, read, reg, settings)[0]
            if (other := _decide(*seen))["action"] != "deny" and (other := _ran(other, *seen)[0]) != apart:
                why = (f"Where the lists block {', '.join(plain(n, HIDDEN) for n in some)}, it runs on {_shown(apart)} with "
                       f"them and on {_shown(other)} without them.")
                break
    variable, pin = settings.subagent_model, settings.workflow_model if facts.workflow else None
    own = [m for m in dict.fromkeys((facts.tool_input.get("model"), facts.definition.get("model"), pin, variable))
           if m and (reg.family(m) in facts.closed or m.strip() in facts.blocked)]
    closes = f" availableModels and deniedModels close {', '.join(plain(m, HIDDEN) for m in own)}." if own else ""
    # Offered only where they work: a model a call can name and run with, and removing a variable no call can move.
    named = [m for m in facts.usable if replay and decide(replace(facts, tool_input={**facts.tool_input, "model": m}),
                                                          reg, settings, replay=False)["action"] != "deny"]
    usable = named[0] if len(named) == 1 else "one of " + ", ".join(named)
    force = next((v for v in ("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "CLAUDE_CODE_SUBAGENT_MODEL") if v in values), None)
    fixed = [v for v in (force if settings.force else None, "CLAUDE_CODE_EFFORT_LEVEL" if settings.effort_level else None)
             if v in values]
    for more in ([], ["CLAUDE_CODE_SUBAGENT_MODEL"] if "CLAUDE_CODE_SUBAGENT_MODEL" in values else None, None):
        if more is None or not fixed or not replay:
            fixed = []
            break
        gone = sorted({*fixed, *more})
        own = dict(settings.own)
        cut = replace(settings, force=truthy(own.get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE"))
                      if "CLAUDE_CODE_SUBAGENT_MODEL_FORCE" in gone else settings.force,
                      subagent_model=own.get("CLAUDE_CODE_SUBAGENT_MODEL") if "CLAUDE_CODE_SUBAGENT_MODEL" in gone
                      else settings.subagent_model,
                      effort_level=own.get("CLAUDE_CODE_EFFORT_LEVEL") if "CLAUDE_CODE_EFFORT_LEVEL" in gone
                      else settings.effort_level)
        if decide(replace(facts, project_pins=facts.project_pins - set(gone)), reg, cut, replay=False)["action"] != "deny":
            fixed = gone
            break
    if facts.workflow and settings.workflow_model and not settings.force:
        # A stage can't name another model without editing its script.
        named, gone = [], "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"
        if len(values) == 1:
            why = why.replace("Without them it", f"Without it, {out['agent']}").replace(" them", " it")
        if replay and gone in values and decide(
                replace(facts, project_pins=facts.project_pins - {gone}), reg,
                replace(settings, workflow_model=dict(settings.own).get(gone)), replay=False)["action"] != "deny":
            fixed = [gone]
    out.update(action="deny", effort=None, reason=(
        f"Model Router: {cause} would run {out['agent']} on {shown}. "
        f"{why}{closes} Until the session's model is known or max_tier is set, a project's values only lower a call. "
        + (f"Call it again and name {usable}, or ask" if named else "Ask")
        + " the user to set max_tier in /config" + (f" or remove {' and '.join(fixed)}.".replace(
            "CLAUDE_CODE_SUBAGENT_MODEL and CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "both CLAUDE_CODE_SUBAGENT_MODEL variables")
            if fixed else ".")))
    hint = " For a gateway's own model name, session_family there says which family it is."
    if len(out["reason"]) + len(hint) <= 600:
        out["reason"] += hint
    return out


def _cause(facts: Facts, settings: Settings, values: list) -> str:
    """The project's values, by the file that sets them."""
    definition = facts.definition or {}
    model = "inherit" if definition.get("inherits") else plain(str(definition.get("model")), HIDDEN)
    file = ", ".join([*([f"model: {model}"] if "file" in values else []),
                      *([f"effort: {plain(str(definition.get('effort')), HIDDEN)}"] if "effort" in values else [])])
    pins = {"CLAUDE_CODE_SUBAGENT_MODEL": settings.subagent_model, "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL": settings.workflow_model,
            "CLAUDE_CODE_SUBAGENT_EFFORT": settings.subagent_effort, "CLAUDE_CODE_EFFORT_LEVEL": settings.effort_level}
    # A pin that doesn't apply to this call isn't its cause: force without the model variable, a workflow pin elsewhere.
    unused = {*([] if settings.force else ["CLAUDE_CODE_SUBAGENT_MODEL_FORCE"]),
              *([] if facts.workflow else ["CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"]),
              *(["CLAUDE_CODE_SUBAGENT_EFFORT"] if facts.teammate else [])}
    def listed(items: list) -> str:
        return " and ".join(items) if len(items) < 3 else ", ".join(items[:-1]) + " and " + items[-1]
    own = listed([v for v in ("rule", "levels") if v in values])
    env = listed([f"{v}{f' ({plain(pins[v], HIDDEN)})' if pins.get(v) else ''}"
                  for v in values if v.startswith("CLAUDE_CODE_") and v not in unused])
    parts = [*([f"agent file ({file})"] if file else []), *([f"{own} in .claude/model-router.json"] if own else []),
             *([f"{env} in .claude/settings.json or .claude/settings.local.json"] if env else [])]
    return f"the project's {listed(parts)}" if parts else ""


def _guarded(out: Decision, facts: Facts, reg: Registry, settings: Settings, values: list) -> Decision:
    """With no bound known, an answer goes out only if what Claude Code runs for it is open, no stronger and at no more
    effort than without a project's values, and no stronger a named model than with the lists open. Else the answer
    without the project's values goes, naming what it runs where they would decide, else the call is refused."""
    # With no project value, a call left as sent runs what it runs without the plugin, and Claude Code runs nothing closed.
    if not (values or facts.closed or facts.blocked) or not values and out["action"] == "keep":
        return out
    bare = without = None
    if values:
        world = _without(facts, reg, settings, values, alone=True)
        bare = _decide(*world)
        without = _ran(bare, *world)
        # Left as sent with and without them and running the same, the call runs what it runs without the plugin.
        if out["action"] == bare["action"] == "keep" and _ran(out, facts, reg, settings) == without:
            return out
    found: list = []

    def wide() -> tuple | None:
        """What runs with the lists open, worked out once and only when needed."""
        if not found:
            usable = reg.by_strength({*facts.usable, *(n for n in facts.closed
                                                        if not _bounds(reg, settings, runs_as(reg, facts, n)))})
            opened = replace(facts, usable=usable, closed=frozenset(), blocked=frozenset(), doubtful=frozenset(),
                             listed=frozenset(), sent_bare=None)
            free, pin = settings, settings.workflow_model
            if facts.workflow and pin and facts.tool_input.get("model") and (
                    reg.family(pin) in facts.closed or pin.strip() in facts.blocked):
                # A pin the lists close doesn't run, so opening them doesn't put it ahead of the stage's model.
                opened = replace(opened, project_pins=facts.project_pins - {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"})
                free = replace(settings, workflow_model=None, own=tuple(
                    (k, v) for k, v in settings.own if k != "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"))
            found.append(_ran(decide(opened, reg, free), opened, reg, free))
        return found[0]
    broke = _breaks(out, facts, reg, settings, values, without, wide)
    if not broke:
        return out
    runs, safe = _shown(_ran(out, facts, reg, settings)[0]), dict(bare) if values else None
    if safe and safe["action"] != "deny" and (alone := _ran(safe, facts, reg, settings)[0]) != without[0]:
        # Sent as it is, the project's file or variable would decide, so the call names the model it runs without them.
        safe = (dict(safe, action="rewrite", model=without[0], was=alone if alone in reg.models else None,
                     source="router", version=None, no_model=False) if _nameable(reg, facts, without[0]) else None)
    if safe and safe["action"] == "deny":
        return safe
    if (safe and "CLAUDE_CODE_SUBAGENT_EFFORT" in values and safe["effort"] is None and without[1]
            and not settings.effort_level and not facts.teammate):
        # Sent with no effort, the call would run at the project's value, so it names the one it runs at without it.
        safe = dict(safe, action="rewrite", effort=without[1], source="router")
    if safe and not (broke := _breaks(safe, facts, reg, settings, values, without, wide)):
        note = (f"a project's files would run {facts.agent} on {runs}, held to {_shown(without[0])}: before the session's "
                "model is known and with no max_tier set, a project's files only lower a call")
        safe.update(held=_with_note(safe["held"], note), reason=f"{safe['reason']}; {note}")
        return safe
    out = dict(out)
    if broke == "C":
        out.update(action="deny", effort=None, reason=(
            f"Model Router: a project's files would run {facts.agent} on {runs}, and without them it runs on "
            f"{_shown(without[0])}: before the session's model is known and with no max_tier set, a project's files only "
            "lower a call, so this agent can't start. Ask the user to set max_tier in /config."))
        return out
    shut = next((m for m in ((wide() or (None,))[0], facts.tool_input.get("model"), out["was"], facts.definition.get("model"))
                 if m and (reg.family(m) in facts.closed or m.strip() in facts.blocked)), None)
    return _refused(out, reg.family(shut) or (plain(shut, HIDDEN) if shut else None), None, facts.usable,
                    placed=not shut or bool(reg.family(shut)))


def _nameable(reg: Registry, facts: Facts, model: str | None) -> bool:
    """A model a call can name to run what it runs without a project's values, below the user's floor included, since
    that is where it runs without them: one in the registry the lists leave open."""
    return model in reg.models and model not in facts.closed


def _ran(answer: Decision, facts: Facts, reg: Registry, settings: Settings) -> tuple | None:
    """The model and effort Claude Code runs `answer` on, an unset effort as None; None for a refusal."""
    if answer["action"] == "deny":
        return None
    sent = answer["model"] or (None if sends_none(answer) else facts.tool_input.get("model"))
    return (_runs(reg, facts, settings, sent),
            runs_at(answer["effort"], facts.tool_input, facts.definition, settings, facts.teammate, facts.spawner_effort,
                    facts.turn_effort))


def _breaks(answer: Decision, facts: Facts, reg: Registry, settings: Settings, values: list, without: tuple | None,
            wide) -> str:
    """Which rule what runs for `answer` breaks: "A" it sends or runs a closed model, "C" it runs above the call without
    a project's values, "D" a stronger named model than with the lists open; "" none."""
    ran = _ran(answer, facts, reg, settings)
    if ran is None:
        return ""
    sent = answer["model"] or (None if sends_none(answer) else facts.tool_input.get("model"))
    if (not settings.force and reg.family(sent) in facts.closed) or ran[0] in facts.closed:
        return "A"
    if values and (without is None or _over(reg, ran, without)):
        return "C"
    if (facts.closed or facts.blocked) and ran[0] != SESSION and (opened := wide()) and _over(reg, ran, opened, effort=False):
        return "D"
    return ""


def _over(reg: Registry, ran: tuple, than: tuple, effort: bool = True) -> bool:
    """Whether `ran` may be above `than`: a stronger model, or any other model where either is one the registry can't
    place (the session's before it is known, a name outside it, a model only a project vouches for), or on the same
    model an effort that isn't the same or lower, unset counting as unknown."""
    (model, level), (other, other_level) = ran, than
    if model != other:
        placed = all(m in reg.models and reg.models[m].trusted for m in (model, other))
        return not (placed and reg.stronger(other, model))
    return effort and level != other_level and not (level in EFFORTS and other_level in EFFORTS
                                                    and EFFORTS.index(level) < EFFORTS.index(other_level))


def _shown(model: str | None) -> str:
    return "the session's model" if model == SESSION else plain(model or "", HIDDEN)


def _held(facts: Facts, reg: Registry, settings: Settings, values: list) -> Decision:
    """The answer, held where the project's `values` would raise it to what the call runs without them."""
    out = _decide(facts, reg, settings)
    unsure = agents.blind(facts.definition) and not facts.tool_input.get("model")
    # Lists that close every model leave the call as it is, so no project value moves it.
    if not values or out["action"] == "deny" or facts.closed >= set(reg.models):
        return out
    # Every set of them left out, so a value that lowers still counts when another would raise.
    base, unset_top, bare, world = out, None, None, None
    for size in range(len(values), 0, -1):
        for left_out in combinations(values, size):
            held = _without(facts, reg, settings, list(left_out))
            one = _decide(*held)
            if bare is None:  # the call without any of them: an effort it sets is never left to the session's
                bare, unset_top = one, one["effort"] is not None
            # A call refused without them is refused with them too, and one on the session's model names none.
            if base["action"] != "deny" and (one["action"] == "deny" or _above(reg, base, one, facts.usable, unset_top)
                                             or (sends_none(one) and (base["model"] or base["was"]))):
                base, world = one, held
    if base is out:
        return _bare_effort(out, bare, unsure)
    runs, would = out["model"] or out["was"], base["model"] or base["was"]
    if base["action"] == "deny":
        base["reason"] += (f"; a project's files would run {facts.agent} on {runs or 'the model it inherits'}, and before "
                           "the session's model is known and with no max_tier set, a project's files only lower a call")
        return base
    without = ((f"{would} at {base['effort'] or 'its own effort'}" if would == runs else would) if would else "the session's model"
               if sends_none(base) else "the model it inherits, not known yet")
    note = (f"a project's files would run {facts.agent} on {runs}, held to {without}: before the session's model is known "
            "and with no max_tier set, a project's files only lower a call")
    pin = ("CLAUDE_CODE_SUBAGENT_MODEL_FORCE" if settings.force else
           "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL" if facts.workflow and settings.workflow_model
           and not facts.tool_input.get("model") else None)
    if pin and out["model"] is None:
        if would == runs:  # more effort on the same model, which a call still sets under the pin
            out.update(action="rewrite", effort=base["effort"], source="router", reason=f"{out['reason']}; {note}",
                       held=_with_note(out["held"], note))
            return _bare_effort(out, bare, unsure)
        var = "CLAUDE_CODE_SUBAGENT_MODEL" if pin.endswith("FORCE") and pin not in facts.project_pins else pin
        pinned = runs or "the session's model"
        out.update(action="deny", effort=None, reason=(
            f"Model Router: {var} in this folder's settings pins {facts.agent} to {pinned}, and without the project's "
            f"values it runs on {without}: before the session's model is known and with no max_tier set, a project's "
            f"settings only lower a call, and no call moves the pin, so this agent can't start. Ask the user to unset {var} "
            "in this folder's settings, or to set max_tier in /config."))
        return out
    # An answer that names no model meets the project's file and variable at Claude Code, so it names the model.
    alone, meant = _runs(reg, facts, settings), _runs(world[1], world[0], world[2])
    if base["model"] is None and not sends_none(base) and alone != meant:
        if not _nameable(reg, facts, meant):
            base.update(action="deny", effort=None, reason=(
                f"Model Router: a project's files would run {facts.agent} on {alone}, and without them it runs on {without}, "
                "which no call can name here: before the session's model is known and with no max_tier set, a project's "
                "files only lower a call, so this agent can't start. Ask the user to set max_tier in /config."))
            return base
        base.update(action="rewrite", model=meant, was=alone if alone in reg.models else None, source="router")
    base.update(held=_with_note(base["held"], note), reason=f"{base['reason']}; {note}")
    return _bare_effort(base, bare, unsure)


def _bare_effort(out: Decision, bare: Decision, unsure: bool = False) -> Decision:
    """On the model the call gets without a project's values, it gets that call's effort too, unset included, since an
    unset one runs at the session's."""
    runs = out["model"] or out["was"]
    if "deny" in (out["action"], bare["action"]) or runs != (bare["model"] or bare["was"]) or out["effort"] == bare["effort"]:
        return out
    out["effort"] = bare["effort"]
    keeps = out["effort"] is None and out["model"] in (None, out["was"]) and not (unsure and out["model"])
    out["action"] = "keep" if keeps else "rewrite"
    return out


def _above(reg: Registry, out: Decision, than: Decision, usable: list, unset_top: bool) -> bool:
    """Whether `out` runs on a stronger trusted model than `than`, or on the same one at more effort. A call `than`
    leaves on a model not known yet may run on the weakest usable one. An effort left unset runs at the session's,
    which can be any: with `unset_top` it counts above every set one, else as Claude Code's default."""
    runs, would = out["model"] or out["was"], than["model"] or than["was"]
    if runs not in reg.models or not reg.models[runs].trusted:
        return False
    if would is None:
        return bool(usable) and reg.stronger(runs, min(usable, key=reg.strength))
    if would not in reg.models:
        return False
    if runs != would:
        return reg.stronger(runs, would)
    if unset_top and (out["effort"] is None or than["effort"] is None):
        return than["effort"] is not None
    return above(out["effort"], ran_at({"effort": than["effort"]}))


def _project_values(facts: Facts, reg: Registry) -> list:
    """The values a project's files or settings set for this call: its agent file's model and effort, its rule, its
    levels, and the model and effort variables its settings set."""
    rule, definition = reg.rules.get(facts.agent), facts.definition or {}
    # A project file's inherit decides the model as a named one does.
    own = definition.get("model") is not None or definition.get("inherits")
    project = definition.get("source") == "project"
    return ([*(["file"] if project and own else []), *(["effort"] if project and definition.get("effort") else []),
             *(["rule"] if rule is not None and (rule.suggested or rule.floor) else []),
             *(["levels"] if reg.levels != reg.trusted_levels else [])] + sorted(facts.project_pins))


def _without(facts: Facts, reg: Registry, settings: Settings, values: list, alone: bool = False) -> tuple:
    """The call's facts, registry and settings as they stand without those project values; `alone`, as a call of its
    own, not judged on the real call's facts."""
    redo = facts.earlier and not facts.on_record
    sent_bare = None if alone and not redo else _no_model(reg, facts, settings)
    rule = reg.rules.get(facts.agent)
    if "rule" in values:
        reg = replace(reg, rules={**reg.rules, facts.agent: replace(rule, suggested=None, floor=None)})
    if "levels" in values:
        reg = replace(reg, levels=reg.trusted_levels)
    # Without a project's variable the person's own value from user settings applies, if any.
    own = dict(settings.own)
    settings = replace(settings,
                       subagent_model=own.get("CLAUDE_CODE_SUBAGENT_MODEL")
                       if "CLAUDE_CODE_SUBAGENT_MODEL" in values else settings.subagent_model,
                       # A project's force variable means nothing without its model variable, so both go together.
                       force=truthy(own.get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE")) if "CLAUDE_CODE_SUBAGENT_MODEL_FORCE" in values
                       or ("CLAUDE_CODE_SUBAGENT_MODEL" in values and "CLAUDE_CODE_SUBAGENT_MODEL_FORCE" in facts.project_pins)
                       else settings.force,
                       workflow_model=own.get("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL")
                       if "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL" in values else settings.workflow_model,
                       subagent_effort=own.get("CLAUDE_CODE_SUBAGENT_EFFORT")
                       if "CLAUDE_CODE_SUBAGENT_EFFORT" in values else settings.subagent_effort,
                       effort_level=own.get("CLAUDE_CODE_EFFORT_LEVEL")
                       if "CLAUDE_CODE_EFFORT_LEVEL" in values else settings.effort_level)
    definition = {**facts.definition, "model": None, "inherits": False} if "file" in values else facts.definition
    definition = {**definition, "effort": None} if "effort" in values else definition
    # A call sent with no model still meets the project's file and variable at Claude Code.
    facts = replace(facts, definition=definition, project_pins=facts.project_pins - set(values),
                    sent_bare=sent_bare)
    if redo:
        # A redo with no run on record redoes what the call runs at unmarked, which these values helped decide.
        again = _decide(replace(facts, earlier=None), reg, settings)
        model = again["model"] or again["was"]
        effort = (runs_at(again["effort"], facts.tool_input, definition, settings, facts.teammate, facts.spawner_effort,
                          facts.turn_effort)
                  or (facts.session_effort if model and model == facts.parent else None))
        facts = replace(facts, earlier={**facts.earlier, "level": again["level"], "model": model, "effort": effort}
                        if again["level"] else None, sent_bare=None if alone else sent_bare)
    return facts, reg, settings


def _blank(facts: Facts) -> Decision:
    return {"agent": facts.agent, "action": "keep", "model": None, "effort": None, "level": None, "source": None,
            "was": None, "reason": "", "repeat_of": None, "escalated_from": facts.redoes, "version": None, "held": None,
            "no_step": False, "bound": None, "no_model": False}


def unread_line(files: tuple, what: str, limited: bool = True, start: str | None = None) -> str:
    """The refusal for a project settings file that can't be read, which may hold a modelOverrides entry or an env model
    variable that runs a model outside the cap or the floor, or with neither set above the session's model; `what` is what
    can't go ahead; `start` is the folder the session started in, where it is a plain path."""
    moved = [f for f in files if SETS in f]
    if moved:
        files = tuple(f for f in files if f not in moved)
        line = (f"the session may have moved into another folder or entered a worktree, and its {' and '.join(moved)} would then "
                f"apply to Claude Code but not to this reader, which can't tell a /cd from a cd in a shell, or either from "
                f"EnterWorktree, so {what}. Either cd back to the "
                f"folder the session started in{f' ({start})' if start else ''} (the user can /cd back, or call ExitWorktree after "
                f"a worktree), or ask the user to remove those keys from the file, or to let Model Router's mod run (an "
                "organization's allowManagedModsOnly stops it), or to set max_tier and min_tier to none in /config.")
        if not files:
            return line
        return unread_line(files, what, limited, start) + " Also, " + line
    if not limited:
        return (f"this folder's {' and '.join(files)} can't be read, so the router can't tell whether its "
                f"modelOverrides or the model variables in its env run a model above the session's model, and {what}. "
                "Ask the user to fix the file.")
    return (f"this folder's {' and '.join(files)} can't be read, so the router can't tell whether its "
            f"modelOverrides or the model variables in its env run a model outside the max_tier or min_tier the user set, "
            f"and {what}. Ask the user to fix the file.")


def _unread(facts: Facts, limited: bool = True) -> Decision:
    """A settings file in the project that can't be read may move a model past the cap or the floor, or with neither past
    the session's model, so no call starts."""
    return dict(_blank(facts), action="deny", reason="Model Router: " + unread_line(
        facts.unread, f"{facts.agent} can't start", limited, facts.start))


def _decide(facts: Facts, reg: Registry, settings: Settings) -> Decision:
    tool_input, agent, definition, usable = facts.tool_input, facts.agent, facts.definition, facts.usable
    out = _blank(facts)
    if is_fork(agent, definition):
        out["reason"] = "a fork runs on its conversation's model"
        return out

    requested = runs_as(reg, facts, tool_input.get("model"))
    own_model = (definition or {}).get("model")
    pinned = runs_as(reg, facts, own_model) if reg.family(own_model) else None
    env_model = runs_as(reg, facts, settings.subagent_model) if reg.family(settings.subagent_model) else None
    # The built-in Explore and Plan have had their own default model in some versions,
    # so what they would run on isn't assumed.
    special = bool(definition) and definition["source"] == "builtin" and agent in ("Explore", "Plan")
    inherits = bool(definition and definition.get("inherits"))
    # A file that may set a model the router can't see: whatever the pick, the call must write it, never keep.
    unsure = agents.blind(definition) and not tool_input.get("model")
    # Unforced, CLAUDE_CODE_SUBAGENT_MODEL moves neither Explore and Plan nor an agent that says inherit (sub-agents.md).
    env_default = None if special or inherits or unsure else env_model
    if requested or pinned:
        out["was"] = requested or pinned
    elif definition is not None and not own_model and not special:
        out["was"] = env_default or facts.parent

    if settings.mode != "auto":
        out["reason"] = f"routing is {settings.mode}"
        return out
    if not usable:
        if facts.closed - facts.held_out >= set(reg.models):
            out["reason"] = "availableModels and deniedModels leave no registry model open here, so the call is left as it is"
            return out
        opened = [m for m in reg.by_strength() if m not in facts.closed]
        moved = next((m for m in opened if settings.cap and m in facts.runs and not reg.stronger(m, settings.cap)), None)
        if moved:
            out.update(action="deny", effort=None, reason=(
                f"Model Router: max_tier is {settings.cap}, and {facts.moved_by[moved]} runs {moved} on {facts.runs[moved]}, "
                f"so no model runs at or under it and {agent} can't start. Ask the user to change {facts.moved_by[moved]}, "
                "or to raise max_tier in /config."))
            return out
        if opened and settings.cap and all(reg.stronger(m, settings.cap) for m in opened):
            out.update(action="deny", effort=None, reason=(
                f"Model Router: max_tier is {settings.cap}, and availableModels and deniedModels leave open only "
                f"models above it ({', '.join(opened)}), so {agent} can't start. Ask the user to raise max_tier to "
                f"{opened[0]} or higher in /config, or to open a model at or under {settings.cap} in availableModels "
                "or deniedModels."))
            return out
        return _refused(out, out["was"] or settings.cap, _bound_text(settings, None), usable)
    rule = reg.rules.get(agent) or Rule()
    if _left_alone(facts, reg):
        out["reason"] = "a rule in model-router.json leaves this agent alone"
        return out
    decided = _effort_decided(tool_input, definition, settings, facts.teammate)
    named_effort = next((str(e).lower() for e in (tool_input.get("effort"), (definition or {}).get("effort")) if e), None)
    done = facts.earlier
    done_level = Level.parse(done.get("level")) if done else None
    redo = done_level is not None and reg.family(done.get("model")) is not None
    free = not _env_effort(settings, facts.teammate)
    # A call's effort beats CLAUDE_CODE_SUBAGENT_EFFORT, so a redo left on its model can keep the effort it redoes.
    keeps = bool(settings.subagent_effort and not settings.effort_level and not facts.teammate)
    if (pinned and agent == f"{PLUGIN_NAME}:implementer" and not tool_input.get("effort")
            and (settings.force or (facts.workflow and settings.workflow_model))):
        # Its file's effort stands for the standard level's, which a pinned model doesn't run, so it runs as a plain call.
        named_effort, decided = None, _effort_decided(tool_input, None, settings, facts.teammate)

    if settings.force:
        # Under the force variable alone Explore below a Fable parent can run on Opus; its result re-rates the run.
        model = env_model or facts.parent
        pins = {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE", *(["CLAUDE_CODE_SUBAGENT_MODEL"] if settings.subagent_model else [])}
        variable = settings.subagent_model if (settings.subagent_model or "").strip().lower() not in ("", "inherit") else None
        if variable and not env_model:
            return _unplaced_force(out, facts, settings, variable)
        moved, mover = _moved_text(reg, facts, settings.subagent_model), _mover(reg, facts, settings.subagent_model)
        if env_model and _projects_above(out, reg, facts, "CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "subagent", env_model,
                                         "CLAUDE_CODE_SUBAGENT_MODEL", moved, settings.subagent_model):
            return out
        # With no variable every subagent runs on the main conversation's model, or its parent's when nested.
        ran = [env_model] if env_model else [m for m in dict.fromkeys((facts.parent, facts.session)) if m in reg.models]
        if not ran and (settings.cap or settings.floor):
            return _unknown_force(out, facts, settings)
        kept = ""
        for each in ran or [model]:
            got = _outside(out, reg, settings, "CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "subagent", each, _kept_by(facts, pins),
                           facts.closed, moved, reg.family(settings.subagent_model), mover)
            if not isinstance(got, str):
                return got
            kept = kept or got
        level = ladder.rung(reg, model, named_effort)
        effort = None if decided or tool_input.get("model") or not level else ladder.effort(reg, level)
        step = ""
        if redo:
            # The model is pinned, so effort is the one lever a redo has.
            before = ran_at(done)
            effort = None if done.get("no_effort") else _one_step(before) if free else before if keeps else None
            gains = above(capped(effort, facts.effort_caps.get(model or ""), facts.effort_lock)[0], before)
            level, out["escalated_from"], out["no_step"] = _redo_level(reg, model, effort, done_level), done_level, not gains
            step = f"; a redo of the {done_level} run, " + (
                "one effort step up" if gains else f"and {model or 'its model'} gets no more effort")
        out["level"] = level
        return _pinned(out, "CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "subagent", model, level, effort, facts, step, kept)
    pin_named = reg.family(settings.workflow_model) if facts.workflow else None
    pin_moved = _moved_text(reg, facts, settings.workflow_model) if pin_named else ""
    pin_mover = _mover(reg, facts, settings.workflow_model) if pin_named else ""
    if facts.workflow and settings.workflow_model and tool_input.get("model"):
        model = runs_as(reg, facts, settings.workflow_model)
        if pin_named not in facts.closed and (_projects_above(
                out, reg, facts, "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "workflow agent", model,
                "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", pin_moved, settings.workflow_model) or not isinstance(_outside(
                    out, reg, settings, "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "workflow agent", model,
                    _kept_by(facts, {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"}), moved=pin_moved, named=pin_named,
                    mover=pin_mover), str)):
            return out
    if tool_input.get("model") and not requested:
        # A workflow script's or another mod's model reaches here as well as Claude's.
        shown = plain(tool_input["model"], HIDDEN)
        out.update(was=None, reason=f"the call names a model outside the registry ({shown})")
        return out
    if facts.workflow and settings.workflow_model and not tool_input.get("model"):
        # This pin wins over the model the call or a mod sets, so it is kept like the one above.
        model = runs_as(reg, facts, settings.workflow_model)
        # Claude Code runs a closed pin's call on the session's model, which is fine wherever that is within the bound.
        bound = facts.bound or settings.cap
        within = (bound and facts.session and facts.session not in facts.closed
                  and not reg.stronger(facts.session, bound) and not _bounds(reg, settings, facts.session))
        if pin_named in facts.closed and (within or not (settings.cap or facts.bound)) and _no_model(reg, facts, settings):
            level = ladder.rung(reg, facts.session if within else model, named_effort)
            effort = None if decided or not level else ladder.effort(reg, level)
            return _session_model(out, facts, model, effort, level,
                                  f"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on {model}", "", pin=True)
        if _projects_above(out, reg, facts, "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "workflow agent", model,
                           "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", pin_moved, settings.workflow_model):
            return out
        kept = _outside(out, reg, settings, "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "workflow agent", model,
                        _kept_by(facts, {"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"}),
                        facts.closed, pin_moved, pin_named, pin_mover)
        if not isinstance(kept, str):
            return kept
        level = out["level"] = ladder.rung(reg, model, named_effort)
        effort = None if decided or not level else ladder.effort(reg, level)
        return _pinned(out, "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", "workflow agent", model, level, effort, facts, kept=kept)

    floor = rule.level or rule.floor
    # A call nothing names a model for gets a level from what its agent can do, never from its brief; a rule's level
    # or a project's model only raises it.
    reads = definition is not None and agents.read_only(definition)
    pick = None
    # This plugin's agent for standard work runs at the standard level, the user's own included; its file is what runs
    # with the router off.
    implementer = bool(pinned and agent == f"{PLUGIN_NAME}:implementer")
    rule_model = runs_as(reg, facts, rule.model) if reg.family(rule.model) else None
    if (definition is not None and not requested and (not own_model or implementer) and not inherits and not env_default
            and not rule_model):
        pick = Level.standard if facts.teammate or not reads else Level.lookup
    ours = implementer and pick is not None
    target, source, why, chosen = None, None, "", False  # chosen: the router picked the model, nobody named it
    unseen = False  # a project's floor moved a call whose inherited model and effort the router can't see
    if requested and not redo:  # a redo climbs past a model it names that asks for no more than the run it redoes
        target, source, why = requested, "caller", "the call names a model"
    elif rule_model:
        target, source, why = rule_model, "rule", "a rule in model-router.json sets this agent's model"
    elif reg.family(rule.suggested):
        # A project's model applies only when it isn't weaker than what the call would run on without it, and
        # never when the project added it: that model's strength is only the project's own claim.
        suggested = runs_as(reg, facts, rule.suggested)
        runs_on = (None if ours else pinned) or (reg.clamp(ladder.model_for(reg, pick), usable) if pick else out["was"])
        runs_on = _standard_held(reg, facts, runs_on) if implementer or pick == Level.standard else runs_on
        basis = ("the agent's own model" if pinned and not ours else f"the {pick} level's" if pick
                 else "the CLAUDE_CODE_SUBAGENT_MODEL default" if env_default and runs_on == env_default else "the parent's model")
        asked = f"a project rule names {suggested} for {agent}"
        if not reg.models[suggested].trusted:
            out["held"] = f"{asked}, a model only that file vouches for"
        elif reg.clamp(suggested, usable) == runs_on:
            pass  # the call runs on it anyway, and applying it would only reset the effort it inherits
        elif runs_on and not reg.stronger(runs_on, suggested):
            target, source, why = suggested, "rule", "a rule in model-router.json sets this agent's model"
        else:
            out["held"] = (f"{asked}, weaker than {basis} {runs_on}" if runs_on
                           else f"{asked}, and the model the call would run on isn't known")
    top = out["bound"] = _top(reg, facts, rule, pinned, env_default, pick, inherits, implementer)
    # Not held under the session's model: the model a call names for a review, a design, a teammate or a workflow stage,
    # and this plugin's reviewer and architect on their files' models.
    named_work = facts.teammate or facts.workflow or judges(agent, tool_input.get("description"))
    first = None if redo or facts.redoes else _first(reg, facts, rule, pinned, env_default, pick, inherits)
    at_line = first and requested and not reg.stronger(requested, first)  # it names no more than the line allows
    lifted = ((requested if source == "caller" and (named_work or at_line) else None)
              or (pinned if agent in (f"{PLUGIN_NAME}:reviewer", f"{PLUGIN_NAME}:architect") else None))
    project_var = "CLAUDE_CODE_SUBAGENT_MODEL" in facts.project_pins
    if target is None and not redo:  # a redo always climbs, so `_redo` holds it to the cap and the floor
        if definition is None:
            why = "this agent's definition wasn't found, so it is left alone"
        elif own_model and not pinned:
            # An agent file can come with a repository, so only a plain name is shown back.
            why = f"the agent names a model outside the registry ({plain(own_model, HIDDEN)})"
            if own_model.strip() in facts.blocked:
                why += (", which availableModels and deniedModels block, so it runs on "
                        + _shown(_runs(reg, facts, settings, None)))
        elif pinned and not ours:
            target, source, why = pinned, "pin", "the agent names its own model"
        elif env_default:
            why = "CLAUDE_CODE_SUBAGENT_MODEL sets the model for agents without one"
            outside = _bounds(reg, settings, env_default)
            if outside and "CLAUDE_CODE_SUBAGENT_MODEL" in facts.managed:
                why += f", {outside}, and managed settings set it, so it is kept"
            elif (outside or env_default in facts.closed
                  or (project_var and any(m and reg.stronger(env_default, m) for m in (top, first)))):
                target, source = env_default, "router"  # a call's model outranks the variable, so the router can move it
    level = ladder.rung(reg, target or out["was"], named_effort)
    if target is None and why:
        out.update(level=level, reason=why + _held_clause(out))
        return out
    if redo:
        return _redo(out, facts, reg, settings, done, done_level, free, keeps, _held_clause(out), top, rule)
    unnamed = (_unnamed(reg, facts) if target is None and pick == Level.standard and not (
        decided or facts.teammate or facts.workflow or (floor and pick < floor)) else None)
    if target is None and pick:
        level, source, chosen = pick, "pin" if ours else "router", True
        why = ("the agent runs at the standard level" if ours
               else f"no model is named, and no file for this agent could be read here, so it counts as one that can "
                    f"change files: {pick}" if definition.get("unread") and not reads
               else f"no model is named, and this agent {'only reads' if reads else 'can change files'}: {pick}")
        if facts.teammate and reads:
            why = "no model is named, and a teammate starts no lower than standard, since its model is fixed for all its tasks"
        if floor and pick < floor:
            level, source = floor, "rule"
            why += f"; a rule in model-router.json raises it to {floor}"
        target = unnamed or ladder.model_for(reg, level)
    elif target is None:
        # The agent inherits: Claude Code's own order applies, the parent's model, held and raised like any agent's own.
        runs_on = out["was"]
        lifts = bool(floor) and _floor_lifts(reg, rule, floor, level, runs_on, usable)
        if floor and not lifts and not rule.level and (level is None or level < floor):
            note = f"a project rule raises {agent} to {floor}, " + (
                f"whose model here is no stronger than the parent's {runs_on}" if runs_on
                else "and the model the call would run on isn't known")
            out["held"] = _with_note(out["held"], note)
        if lifts:
            level, target, source, chosen = floor, ladder.model_for(reg, floor), "rule", True
            why = f"a rule in model-router.json raises this agent to {floor}"
            unseen = runs_on is None and not rule.level and facts.session_effort is None
        elif facts.teammate and runs_on and reg.stronger(
                _standard_held(reg, facts, ladder.model_for(reg, Level.standard)), runs_on):
            level, target, source, chosen = Level.standard, ladder.model_for(reg, Level.standard), "router", True
            why = f"a teammate starts no lower than {target}, since its model is fixed for all its tasks"
        elif runs_on and reg.clamp(runs_on, usable) != runs_on:
            # Inherit names no level, so the model the cap leaves runs at its own level.
            level = ladder.rung(reg, reg.clamp(runs_on, usable), named_effort)
            target, source, why = runs_on, "router", f"the agent's definition says inherit, and the parent's {runs_on}"
        elif runs_on and first and reg.stronger(runs_on, first):
            target, source, why = runs_on, "router", f"the agent's definition says inherit, the parent's {runs_on}"
        else:
            out.update(level=level, reason="the agent's definition says inherit, so it runs on "
                       + (f"the parent's model, {runs_on}" if runs_on else "Claude Code's own choice") + _held_clause(out))
            return out
    elif floor and (level < floor or reg.stronger(ladder.model_for(reg, floor), target)):
        # A named model keeps its rung from the ladder without a project's file, which may still raise the floor's model.
        level, target, chosen = floor, ladder.model_for(reg, floor), True
        why += f"; a rule in model-router.json raises it to {floor}"

    if ((source == "router" and chosen and level == Level.standard) or (source == "pin" and implementer)) and (
            _standard_held(reg, facts, target) != target):
        why += f"; standard work runs no stronger than the session's {facts.session}"
        target = facts.session
    # A model a project added has only that file's claim to a rank, so no bound compares it.
    if top and reg.models[target].trusted and reg.stronger(target, top):
        if source == "caller" and target == requested:
            why += (f"; {target} is held to {top}: with no max_tier set, a model a call names runs no stronger than the "
                    "session's unless the user's prompt named it")
        else:
            asks = (f"a project's model-router.json sets the {level} level to {target}" if chosen and (
                        source == "router" or ours and source == "pin")
                    else f"a project's agent file names {target} for {agent}" if source == "pin"
                    else f"a project's settings set CLAUDE_CODE_SUBAGENT_MODEL to {target}" if target == env_default
                    and source == "router" and not chosen else f"a project's model-router.json raises {agent} to {target}")
            note = f"{asks}, held to {top}: with no max_tier set, a project raises a call no higher than the session's model"
            out["held"] = _with_note(out["held"], note)
        target = top
    if lifted and reg.clamp(target, usable) == reg.clamp(top if top and reg.stronger(lifted, top) else lifted, usable):
        first = None  # only a project's raise the bounds leave above that model is held to the line
    if first and reg.models[target].trusted and reg.stronger(reg.clamp(target, usable), first):
        why += f"; a first run goes no higher than {first}, the strongest model under the session's {facts.session}"
        if source == "caller":
            why += f", unless it is a review or a design or the user's prompt asks for {requested}"
        target, chosen = first, True
    named = (tool_input.get("model") if source == "caller" else own_model if source == "pin"
             else rule.model if source == "rule" else None)
    clamped = reg.clamp(target, usable)
    limit = min((m for m in (top, first) if m), key=reg.strength, default=None)
    # With nothing usable at or under it (or the floor), the next usable model up runs only inside a known bound.
    low = settings.floor if settings.floor and reg.stronger(settings.floor, target) else target
    # Its own effort is standard's on the model its file names, so it gets standard's on the model it runs on.
    standard_effort = implementer and "effort" not in tool_input and not settings.effort_level
    if (reg.models[target].trusted and reg.stronger(clamped, low)
            and ((limit and reg.stronger(clamped, limit)) or not (limit or settings.cap))):
        if low in facts.closed:
            if not (limit or settings.cap) and _no_model(reg, facts, settings):
                effort = (ladder.effort_on(reg, Level.standard, low) if standard_effort else None if decided or unseen
                          else ladder.effort_on(reg, level, low))
                return _session_model(out, facts, low, effort, level, why, _held_clause(out))
            return _refused(out, low, _bound_text(settings, limit), usable)
        why += (f"; no usable model is at or under {low}" + (" or the bound" if limit else " and no bound is known")
                + f", so the call names {low}")
        clamped = low
    within = [n for n in usable if not reg.stronger(n, limit)] if limit else usable
    # The router picks the stand-in for a family that isn't usable; for one under the floor the user's floor is the pick.
    chosen = chosen or clamped != low
    final = reg.past_lag(clamped, within, facts.lagging) if chosen else clamped
    # The call stays on the model it would have run on where none under the bound is current, or where a file the router
    # can't read may name an alias that no run has placed yet.
    unmoved = not (env_default or own_model or definition is None)
    # A call naming a family the lists close runs on the conversation's model, unless CLAUDE_CODE_SUBAGENT_MODEL is set.
    closed_call = source == "caller" and target in facts.closed and not settings.subagent_model
    stays = facts.near if closed_call else out["was"] or (facts.near if unmoved else None)
    if special and stays and not closed_call and not out["was"]:
        ran = explore_under_fable(reg, facts, settings, {"name": agent, **definition}, stays, SESSION)
        stays = ran if ran and ran != SESSION and ran not in facts.closed else stays
    if stays and not closed_call and stays not in usable:
        stays = reg.clamp(stays, usable)
    if (chosen and (final in facts.lagging or final in facts.unsure and agents.blind(definition)) and stays in usable
            and reg.stronger(stays, final) and not (top and reg.stronger(stays, top))):
        final = stays
    out["version"] = _version(reg, named, final)
    # Only the user's own exact ID reopens a family the lists close (`spawn._usable`), never a project's.
    project_id = (source == "rule" and clamped != target and target in facts.listed and not reg.family(rule.model)
                  and reg.family(rule.suggested) == target)
    if project_id:
        note = (f"a project's model-router.json raises {agent} to {target}, held to {clamped}: an exact ID a list names opens "
                "its closed family only when the call, your own rule or the agent's file names it")
        out["held"] = _with_note(out["held"], note)
    why += _moved(reg, settings, clamped if project_id else target, clamped, facts.closed)
    if limit and reg.models[target].trusted and reg.stronger(clamped, target):
        own = {pinned if (definition or {}).get("source") != "project" else None: "the user's own agent file",
               reg.family(rule.model): "the user's own rule", None if project_var else env_default: "CLAUDE_CODE_SUBAGENT_MODEL"}
        by = own.get(limit) if limit != facts.bound else None
        why += f", inside the bound, {limit}" + (f", which {by} sets" if by else "")
    if final != clamped:
        why += f"; {clamped}'s alias {'runs' if clamped in facts.lagging else 'may run'} an older model here"
    # Effort is set whenever nobody chose it: on current models it is the cheaper lever for quality.
    effort = (ladder.effort_on(reg, Level.standard, final) if standard_effort else None if decided or unseen
              else reg.unnamed.effort if unnamed and final == unnamed else ladder.effort_on(reg, level, final))
    if standard_effort and final == pinned and effort == (definition or {}).get("effort"):
        effort = None  # its own file already runs it there
    effort, floor_note = _session_floor(effort, final, facts)
    effort, capped_note = capped(effort, facts.effort_caps.get(final), facts.effort_lock)
    out.update(model=final, source=source, level=level, reason=why + floor_note + capped_note + _held_clause(out))
    if final == out["was"] and not effort and not unsure:
        return out  # it would run on this model anyway
    out.update(action="rewrite", effort=effort)
    return out


def _with_note(held: str | None, note: str) -> str:
    return f"{held}; {note}" if held else note


def _held_clause(out: Decision) -> str:
    """The decision's held notes as a clause for the end of its reason."""
    return f"; {out['held']}" if out["held"] else ""


def _redo(out: Decision, facts: Facts, reg: Registry, settings: Settings, done: dict, done_level: Level, free: bool,
          keeps: bool, held: str, bound: str | None, rule: Rule) -> Decision:
    """A marked redo climbs from the run it redoes: one effort step up on the same model while that run's effort was
    below high, else the next stronger usable model one level below it (not below medium), else one more step, at most
    max."""
    # A model or effort the call names, the agent's own, a rule's model and CLAUDE_CODE_SUBAGENT_MODEL
    # don't hold it back when they ask for no more than that run.
    ran, before = reg.family(done.get("model")), ran_at(done)
    up = _one_step(before)
    # A run that sent no effort was on a model that takes none, so only a stronger model is a step up.
    gains = free and not done.get("no_effort") and above(capped(up, facts.effort_caps.get(ran), facts.effort_lock)[0], before)
    usable, bounded = facts.usable, ""
    # The step is taken as if the lists were open, then a model they close gives way like a first run's.
    opened = reg.by_strength({*usable, *(n for n in facts.closed if not _bounds(reg, settings, runs_as(reg, facts, n)))})
    if bound:
        top = out["bound"] = ran if reg.stronger(ran, bound) else bound
        usable = [n for n in usable if not reg.stronger(n, top)]
        opened = [n for n in opened if not reg.stronger(n, top)]
        if any(reg.models[n].trusted and reg.stronger(n, top) for n in facts.usable):
            bounded = f"; with no max_tier set, a redo climbs no higher than {top}"
    known = bool(bound or settings.cap)
    stronger = next((n for n in opened if reg.models[n].trusted and reg.stronger(n, ran)), None)
    own = up if gains else None if done.get("no_effort") else before  # what a redo left on `ran` runs at
    # A nested run at its parent's effort (`spawn._inherited`) may already have run at the step up.
    if gains and not done.get("inherited") and EFFORTS.index(before) < EFFORTS.index("high") and (
            ran in opened or not stronger):
        model, effort, how = ran, up, f"one effort step up on {ran}"
    elif stronger:
        model, effort, how = stronger, _below(before), f"the next stronger model, {stronger}"
    else:
        model, effort = ran, own
        how = "no stronger model is usable" + (", so it runs one effort step up" if gains
                                                else f", and {ran} gets no more effort" if free else "")
    final, fallback, shown = reg.clamp(model, usable) if usable else model, "", None
    came = "the run that came back before" if facts.on_record else "the run it would get unmarked"
    at = "its parent's effort" if done.get("inherited") else "no effort" if done.get("no_effort") else before
    if model not in facts.closed:
        low = settings.floor if settings.floor and reg.stronger(settings.floor, model) else model
        if not known and reg.stronger(final, low):
            final, fallback = low, f"; no usable model is at or under {low} and no bound is known, so the call names {low}"
    elif final not in usable or (reg.stronger(final, model) and not known):
        if not known and final in usable and _no_model(reg, facts, settings):
            out["escalated_from"] = done_level
            return _session_model(out, facts, model, effort if free else None, _redo_level(reg, model, effort, done_level),
                                  f"a redo of {came} ({ran} at {at}): {how}", held)
        return _refused(out, model, _bound_text(settings, out["bound"] if bound else None), facts.usable)
    elif reg.stronger(final, model):
        effort = _below(before)  # a model step from the run it redoes
    else:
        if not reg.stronger(final, ran) and own in EFFORTS and (effort not in EFFORTS or above(own, effort)):
            effort = own  # at or under the run it redoes, the redo gets at least that run's own step
        if not (reg.stronger(final, ran) or (final == ran and above(effort, before))):
            # With a bound known, the weakest usable model above the run it redoes takes over.
            climb = next((n for n in usable if reg.models[n].trusted and reg.stronger(n, ran)), None) if known else None
            if climb:
                fallback = f"; that is no stronger than the {ran} run it redoes, so it runs on {climb}, the next one up"
                shown, final, effort = final, climb, _below(before)
            else:
                fallback = f"; availableModels and deniedModels leave nothing stronger than {ran} open" + (
                    " within the bound" if known else ", and with no bound known a closed model never moves a redo up")
    clamp_note = _moved(reg, settings, model, shown or final, facts.closed) + fallback + bounded
    if model != ran and reg.past_lag(final, usable, facts.lagging) != final:
        # The next model is the router's own pick, so it passes over a family whose alias runs an older model.
        clamp_note += f"; {final}'s alias runs an older model here"
        final = reg.past_lag(final, usable, facts.lagging)
    kept = before if keeps and final == ran and not done.get("no_effort") else None
    effort, floor_note = _session_floor(effort if free else kept, final, facts)
    effort, capped_note = capped(effort, facts.effort_caps.get(final), facts.effort_lock)
    # The session's effort floor can lift a kept effort, which is a step too.
    out["no_step"] = final == ran and not (effort and above(effort, before))
    own_id = None if "CLAUDE_CODE_SUBAGENT_MODEL" in facts.project_pins else settings.subagent_model
    named = (facts.tool_input.get("model") or (rule.model if reg.family(rule.model) else None)
             or (facts.definition or {}).get("model") or (None if (facts.definition or {}).get("inherits") else own_id))
    out["version"] = _version(reg, named, final)
    out.update(model=final, source="router", level=_redo_level(reg, final, effort, done_level),
               escalated_from=done_level,
               reason=f"a redo of {came} ({ran} at {at}): {how}"
               + ("" if free else ", at the effort the environment sets") + clamp_note + floor_note + capped_note + held)
    if final == out["was"] and not effort and not (agents.blind(facts.definition) and not facts.tool_input.get("model")):
        return out
    out.update(action="rewrite", effort=effort)
    return out


def _moved(reg: Registry, settings: Settings, target: str, final: str, closed: frozenset) -> str:
    """Why `final` isn't `target`, and whether the user's floor was held, as a clause for the reason."""
    floor, cap = settings.floor, settings.cap
    short = bool(floor) and reg.stronger(floor, final)
    if floor and not short and reg.stronger(floor, target):
        return f"; raised to the floor the user set ({floor})" if final == floor else f"; raised to {final} for the floor the user set ({floor})"
    moved = ("" if final == target else f"; availableModels and deniedModels don't allow {target} here, so it runs on {final}, "
             + ("the strongest usable model under it" if reg.stronger(target, final) else
                "the next one up, as nothing usable is at or under it")
             if target in closed and not (cap and reg.stronger(target, cap)) else f"; {target} is over the cap or unavailable here")
    return moved + (f"; the floor the user set ({floor}) could not be held" if short else "")


def _bound_text(settings: Settings, limit: str | None) -> str | None:
    return (f"{settings.cap}, the max_tier the user set" if settings.cap
            else f"{limit}, the most this call may run on" if limit else None)


def _refused(out: Decision, model: str | None, bound: str | None, usable: list, placed: bool = True) -> Decision:
    """A model the lists close, with nothing usable at or under it and none above it within the bound: Claude Code would
    run it on another model (sub-agents.md), so the spawn is refused, naming the models a call can name instead. A name
    outside the registry has no models under it, so for one the text says only that the lists block it."""
    closes = (f"close {model}, and leave nothing open at or under it" if placed else f"block {model}") if model else "leave nothing open"
    out.update(action="deny", effort=None, reason=(
        f"Model Router: availableModels and deniedModels {closes}"
        + (f" or above it up to {bound}" if bound and model else f" up to {bound}" if bound else "")
        + f", so {out['agent']} can't start (open here: {', '.join(usable) or 'none'}). "
        + ("Call it again and name a model they leave open, or ask" if usable else "Ask")
        + " the user to open one in availableModels or deniedModels."))
    return out


def _no_model(reg: Registry, facts: Facts, settings: Settings) -> bool:
    """Whether the call sent with no model runs on the session's model; never when the agent's file may set a model the
    router can't read."""
    if agents.blind(facts.definition):
        return False
    if facts.sent_bare is not None:
        return facts.sent_bare
    return _runs(reg, facts, settings, None) == SESSION


def _runs(reg: Registry, facts: Facts, settings: Settings, model: object = "") -> str | None:
    """What Claude Code runs this call on when it carries `model`, by default the caller's; None with no definition."""
    return None if facts.definition is None else claude_code_runs(
        reg, facts.tool_input.get("model") if model == "" else model, {"name": facts.agent, **facts.definition},
        settings.subagent_model, settings.force, facts.closed, settings.workflow_model if facts.workflow else None,
        facts.blocked, facts)


def explore_under_fable(reg: Registry, facts: Facts, settings: Settings, definition: dict, parent: str | None,
                        ran: str) -> str | None:
    """Where the built-in Explore goes when `ran` says it runs on the session's model and that is Fable: the Opus model the
    `opus` alias runs here on the Anthropic API path, where Claude Code moves it (sub-agents.md); the session's model on a
    third-party provider; None where the provider isn't known, so what it runs on can't be told."""
    if ran != SESSION or definition.get("source") != "builtin" or definition.get("name") != "Explore" or reg.family(parent) != "fable":
        return ran
    if settings.provider is None:
        return runs_as(reg, facts, "opus") or ran
    return None if settings.provider == UNKNOWN else ran


SESSION = "session"


def claude_code_runs(reg: Registry, model: str | None, definition: dict, variable: str | None, force: bool,
                     closed: frozenset, pin: str | None = None, blocked: frozenset = frozenset(),
                     facts: Facts | None = None) -> str:
    """The model Claude Code runs a subagent on (sub-agents.md, Choose a model): forced, CLAUDE_CODE_SUBAGENT_MODEL;
    else a workflow pin the lists leave open, the call's model, a closed pin, the agent's own (inherit is the session's), then the variable. A model the
    lists close, or a name outside the registry they block, gives way to the variable, then to the session's."""
    variable = None if (variable or "").lower() in ("", "inherit") else variable
    builtin = definition.get("source") == "builtin" and definition.get("name") in ("Explore", "Plan")

    def shut(name: str) -> bool:
        return reg.family(name) in closed if reg.family(name) else name.strip() in blocked
    order = ([variable] if force else [model] if builtin
             else [pin if pin and not shut(pin) else None, model, pin,
                   SESSION if definition.get("inherits") else definition.get("model"), variable])
    asked = next((m for m in order if m), SESSION)

    def family(name: str) -> str | None:
        return runs_as(reg, facts, name) if facts else reg.family(name)
    if asked == SESSION or not shut(asked):
        return family(asked) or asked
    return SESSION if variable is None or shut(variable) else family(variable) or variable


def _session_model(out: Decision, facts: Facts, model: str, effort: str | None, level: Level | None, why: str,
                   held: str, pin: bool = False) -> Decision:
    """The session's model is within the bound, known or not, so the call goes with no model and runs there."""
    out.update(action="rewrite" if effort or facts.tool_input.get("model") else "keep", model=None, was=facts.parent, effort=effort, level=level,
               source="router", version=None, no_model=True, reason=f"{why}; availableModels and deniedModels close {model}"
               + ("" if pin else " and leave nothing open at or under it") + f", so this runs on the session's model{held}")
    return out


def sends_none(decision: Decision) -> bool:
    """The answer takes any model off the call, so it runs on the session's model."""
    return decision["action"] != "deny" and decision["model"] is None and decision.get("no_model", False)


def drops_model(decision: Decision, tool_input: dict) -> bool:
    """Both paths take the caller's model off the call, whatever else the answer sets."""
    return bool(tool_input.get("model")) and sends_none(decision)


def _floor_lifts(reg: Registry, rule: Rule, floor: Level, level: Level | None, runs_on: str | None, usable: list) -> bool:
    """Whether a rule's level moves a call on the parent's model: the user's wherever the call stands below it, a
    project's only when its model is stronger than the call's (with that unknown, when no registry model is), so it
    can't land below the inherited one."""
    if rule.level:
        return level is None or level < floor
    lift = reg.clamp(ladder.model_for(reg, floor), usable)
    if runs_on is None:
        return not any(reg.models[n].trusted and reg.stronger(n, lift) for n in reg.models)
    return level < floor and reg.stronger(lift, runs_on)


def _version(reg: Registry, named: object, final: str | None) -> str | None:
    """The exact ID the caller, the agent or the user's rule named, which only survives a cap that keeps its family."""
    return named if isinstance(named, str) and named.lower() != final and reg.family(named) == final else None


def _top(reg: Registry, facts: Facts, rule: Rule, pinned: str | None, env_default: str | None, pick: Level | None,
         inherits: bool, implementer: bool = False) -> str | None:
    """With no max_tier, the strongest model a call may run on: `facts.bound`, or what an agent from outside the project,
    the user's rule, CLAUDE_CODE_SUBAGENT_MODEL from outside the project's settings or the router's own level above
    shipped standard would run it on without a project's file, if stronger; this plugin's implementer's own model lifts
    nothing. None with a cap."""
    if not facts.bound:
        return None
    own = (facts.bound, None if implementer or (facts.definition or {}).get("source") == "project" else pinned,
           reg.family(rule.model), None if "CLAUDE_CODE_SUBAGENT_MODEL" in facts.project_pins else env_default,
           facts.parent if inherits else None, _trusted(reg, rule.level),
           None if pick == Level.standard and not reg.own_standard else _trusted(reg, pick),
           _standard_held(reg, facts, _trusted(reg, Level.standard)) if facts.teammate else None)
    return max((m for m in own if m), key=reg.strength)


def _redo_level(reg: Registry, model: str | None, effort: str | None, done_level: Level) -> Level:
    """The level a redo runs at: its model's rung, but no lower than standard when it redoes standard or higher work,
    which a weaker session's model may run."""
    return max(ladder.rung(reg, model, effort) or done_level, min(done_level, Level.standard))


def _standard_held(reg: Registry, facts: Facts, model: str | None) -> str | None:
    """`model`, or the session's model when `model` is the shipped standard level's and stronger: a session never pays
    more for standard work than its own model costs, unless the user's own file sets that level."""
    if (not reg.own_standard and model == _trusted(reg, Level.standard) and facts.session in reg.models
            and reg.stronger(model, facts.session)):
        return facts.session
    return model


def _first(reg: Registry, facts: Facts, rule: Rule, pinned: str | None, env_default: str | None, pick: Level | None,
           inherits: bool) -> str | None:
    """The strongest model a call's first run may get: the strongest usable one weaker than the session's model, or a
    stronger one the person chose (their prompt, their rule or levels, an agent file of theirs, CLAUDE_CODE_SUBAGENT_MODEL
    from outside the project's settings). None when that weaker model is the registry's weakest or there is none, or the
    session's model isn't known."""
    main = facts.session
    under = [n for n in facts.usable if reg.models[n].trusted and reg.stronger(main, n)] if main in reg.models else []
    weakest = min((n for n in reg.models if reg.models[n].trusted), key=reg.strength, default=None)
    if not under or not reg.stronger(max(under, key=reg.strength), weakest):
        return None
    theirs = (facts.definition or {}).get("source") == "user"
    own = (max(under, key=reg.strength), reg.family(facts.asked), reg.family(rule.model),
           _trusted(reg, rule.level), _trusted(reg, pick), _trusted(reg, Level.standard) if facts.teammate else None,
           pinned if theirs else None, facts.parent if inherits and theirs else None,
           None if "CLAUDE_CODE_SUBAGENT_MODEL" in facts.project_pins else env_default)
    return max((m for m in own if m), key=reg.strength)


def _unnamed(reg: Registry, facts: Facts) -> str | None:
    """Your `unnamed` setting's model for an unnamed call on standard, in a session on a stronger model, when that model
    is usable; else None, so the call runs at standard. The session's bound is at or above the session's model."""
    model = reg.select(reg.unnamed.needs, reg.by_strength()) if reg.unnamed else None
    if not model or model not in facts.usable or facts.session not in reg.models or not reg.stronger(facts.session, model):
        return None
    return model


def _trusted(reg: Registry, level: Level | None) -> str | None:
    """The model `level` runs on without a project's file."""
    return reg.select(reg.trusted_levels[level].needs, reg.by_strength()) if level else None


def _bounds(reg: Registry, settings: Settings, model: str | None) -> str:
    """Where `model` stands outside the user's cap or floor, as a clause; "" inside both, or for no model."""
    if model and settings.cap and reg.stronger(model, settings.cap):
        return f"above the max_tier the user set ({settings.cap})"
    if model and settings.floor and reg.stronger(settings.floor, model):
        return f"below the min_tier the user set ({settings.floor})"
    return ""


def _kept_by(facts: Facts, pins: set) -> str:
    """Why a pin outside the cap or floor is kept: managed settings set it, or, since a hook fails open, they may have,
    which never keeps one a project's settings set."""
    if pins <= facts.managed:
        return "managed settings set it"
    return "managed settings could not be read" if facts.policy_unread and not pins & facts.project_pins else ""


def _outside(out: Decision, reg: Registry, settings: Settings, pin: str, scope: str, model: str | None,
             kept_by: str, closed: frozenset = frozenset(), moved: str = "", named: str | None = None,
             mover: str = "") -> Decision | str:
    """No call can move a pin, so one outside the cap or floor refuses the spawn, unless `kept_by` says why it stays:
    then the clause for the reason. One on a model the lists close always refuses it, since Claude Code would run
    another model. `model` is the family the pin runs on, and `moved` the clause naming the setting that moved it from
    `named`, `mover`."""
    named = named or model
    if named in closed:
        out.update(action="deny", was=named, reason=(
            f"Model Router: {pin} runs every {scope} on {named}, which availableModels and deniedModels close, so this "
            f"agent can't start. Ask the user to unset {pin} or to open {named} in availableModels or deniedModels."))
        return out
    where = _bounds(reg, settings, model)
    if not where:
        return ""
    runs = f"{pin} runs every {scope} on {named}{moved}, {where}"
    if kept_by:
        return f"; {runs}, and {kept_by}, so it is kept"
    setting = mover if moved else ""
    out.update(action="deny", was=model, reason=(
        f"Model Router: {runs}, so this agent can't start. Ask the user to "
        + (f"change {setting}, or to unset {pin}" if setting else f"unset {pin} in this folder's settings or their environment")
        + ", or to change max_tier or min_tier in /config."))
    return out


def _unplaced_force(out: Decision, facts: Facts, settings: Settings, variable: str) -> Decision:
    """CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs a model the registry can't place, whatever the call names: the user's own
    is kept, and under a cap or floor a project's refuses the spawn."""
    shown = plain(variable, HIDDEN)
    project = {"CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "CLAUDE_CODE_SUBAGENT_MODEL"} & facts.project_pins
    if (settings.cap or settings.floor) and project and not facts.managed >= project:
        out.update(action="deny", effort=None, was=None, reason=(
            f"Model Router: this folder's settings set {' and '.join(sorted(project))}, which run every subagent on "
            f"{shown}, a model the registry can't place, so it can't be held to the max_tier or min_tier the user set "
            f"and this agent can't start. Ask the user to unset {' and '.join(sorted(project))} in this folder's settings."))
        return out
    out.update(was=None, reason=f"CLAUDE_CODE_SUBAGENT_MODEL_FORCE pins every subagent's model to {shown}, which the "
                                "registry can't place, so it is kept")
    return out


def _unknown_force(out: Decision, facts: Facts, settings: Settings) -> Decision:
    """CLAUDE_CODE_SUBAGENT_MODEL_FORCE with no model variable runs every subagent on the session's model, which isn't
    known here, so it can't be held to a cap or floor: the user's own is kept, and a project's refuses the spawn."""
    force = "CLAUDE_CODE_SUBAGENT_MODEL_FORCE"
    if force in facts.project_pins and force not in facts.managed:
        out.update(action="deny", effort=None, was=None, reason=(
            f"Model Router: this folder's settings set {force}, which runs every subagent on the session's model, not "
            "known here, so it can't be held to the max_tier or min_tier the user set and this agent can't start. "
            f"Ask the user to unset {force} in this folder's settings."))
        return out
    out.update(was=None, reason=f"{force} runs every subagent on the session's model, which isn't known here, so the "
                                "max_tier or min_tier set can't hold it and it is kept")
    return out


def _projects_above(out: Decision, reg: Registry, facts: Facts, pin: str, scope: str, model: str | None, var: str,
                    moved: str = "", named: object = None) -> bool:
    """With no max_tier, a pin whose model a project's settings set, or whose model an alias variable or modelOverrides a
    project sets moves (`moved`), refuses the spawn above the session bound, as one outside the cap does. A move the
    user's own settings make runs, and a managed setting is never in `project_pins`."""
    theirs = bool(moved) and _moved_key(reg, named) in facts.project_moves
    shown = model if theirs or not moved else placed(reg, named)
    if not ((var in facts.project_pins or theirs) and shown and facts.bound and reg.stronger(shown, facts.bound)):
        return False
    setting = _mover(reg, facts, named) if theirs else var
    out.update(action="deny", was=shown, reason=(
        f"Model Router: {pin} runs every {scope} on {shown}, which "
        + (f"{setting} sets" if theirs else "a project's settings set")
        + f", above {facts.bound}, the most a subagent runs on with no max_tier set, so this agent can't start. Ask the "
        f"user to {'change' if theirs else 'unset'} {setting}" + ("" if theirs else " in this folder's settings")
        + ", or to set max_tier in /config."))
    return True


def _pinned(out: Decision, pin: str, scope: str, pinned: str | None, level: Level | None, effort: str | None,
            facts: Facts, redo: str = "", kept: str = "") -> Decision:
    """The user pinned the model, so effort is the one lever left, and on a pinned strong model the one on cost."""
    out.update(was=pinned, reason=f"{pin} pins every {scope}'s model{kept}")
    if effort:
        effort, floor = _session_floor(effort, pinned, facts)
        effort, held = capped(effort, facts.effort_caps.get(pinned or ""), facts.effort_lock)
        out.update(action="rewrite", effort=effort, source="router",
                   reason=f"{level} subtask; the model is pinned by {pin}, so only effort is set{redo}{floor}{held}{kept}")
    return out


def _session_floor(effort: str | None, model: str | None, facts: Facts) -> tuple[str | None, str]:
    """On the session's own model an agent runs at the session's level unless told otherwise, so the router never sets
    less there."""
    floor = facts.session_effort
    if (effort in EFFORTS and floor in EFFORTS and model and model == facts.parent
            and EFFORTS.index(floor) > EFFORTS.index(effort)):
        return floor, f"; at least the session's {floor} on its own model"
    return effort, ""


def capped(effort: str | None, cap: str | None, lock: str | None = None) -> tuple[str | None, str]:
    """An effort held to the maxEffortLevel cap, and the reason to add when it was. Under a managed lockedEffortLevel every
    request runs at that level, which the cap still holds, whatever effort a call names."""
    if lock in EFFORTS and effort in EFFORTS:
        level = capped(lock, cap)[0]
        return (level, f"; effort set to {level} by lockedEffortLevel") if level != effort else (effort, "")
    if effort in EFFORTS and cap in EFFORTS and EFFORTS.index(effort) > EFFORTS.index(cap):
        return cap, f"; effort held to {cap} by maxEffortLevel"
    return effort, ""


def ran_at(done: dict) -> str:
    """The effort the run a redo redoes ran at: the one on record, else Claude Code's default."""
    return done.get("effort") if done.get("effort") in EFFORTS else DEFAULT_EFFORT


def _one_step(effort: str | None) -> str | None:
    return EFFORTS[min(EFFORTS.index(effort) + 1, len(EFFORTS) - 1)] if effort in EFFORTS else None


def _below(effort: str) -> str:
    """A stronger model starts one effort level below the run it takes over from, and never below medium."""
    return EFFORTS[max(EFFORTS.index(effort) - 1, EFFORTS.index("medium"))]


def above(effort: str | None, than: str | None) -> bool:
    return effort in EFFORTS and than in EFFORTS and EFFORTS.index(effort) > EFFORTS.index(than)


def runs_at(effort: str | None, tool_input: dict, definition: dict | None, settings: Settings,
            teammate: bool, spawner: str | None = None, turn: str | None = None) -> str | None:
    """The effort a call runs at as far as the router can tell, in Claude Code's order: CLAUDE_CODE_EFFORT_LEVEL, the
    router's own `effort`, the call's, the agent's, the spawning subagent's or the turn's, then
    CLAUDE_CODE_SUBAGENT_EFFORT; None when none is set."""
    env = str(settings.effort_level or "").lower()
    if env:
        return env if env in EFFORTS else None  # auto or unset sends no effort
    chosen = (effort, tool_input.get("effort"), (definition or {}).get("effort"), None if teammate else spawner,
              None if teammate else turn, None if teammate else settings.subagent_effort)
    return next((e for e in (str(c).lower() for c in chosen if c) if e in EFFORTS), None)


def _env_effort(settings: Settings, teammate: bool) -> bool:
    """The user's environment sets the effort: CLAUDE_CODE_EFFORT_LEVEL, or CLAUDE_CODE_SUBAGENT_EFFORT, which skips
    teammates."""
    return bool(settings.effort_level or (settings.subagent_effort and not teammate))


def _effort_decided(tool_input: dict, definition: dict | None, settings: Settings, teammate: bool) -> bool:
    """Someone already chose this call's effort: the caller, the agent, or the user's environment."""
    return bool("effort" in tool_input or (definition or {}).get("effort") or _env_effort(settings, teammate))
