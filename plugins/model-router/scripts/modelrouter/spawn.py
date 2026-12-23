"""One procedure for every spawn, whichever path it came by: decide (facts and decision, writing nothing), then record
(ledger row and route), with the path free to adjust between."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, replace

from . import agents, allowlist, calls, launch, router, session, settings, store
from . import config as cfg
from .allowlist import Allowlist
from .config import EFFORTS, Level
from .registry import Registry, Rule


@dataclass
class Spawn:
    hook_input: dict
    snap: settings.Snapshot
    key: str
    facts: router.Facts
    decision: router.Decision


def facts(hook_input: dict, snap: settings.Snapshot, call: tuple[str, str] | None = None,
          common: tuple | None = None) -> router.Facts:
    reg = snap.registry
    tool_input = cfg.tool_input(hook_input)
    agent = (call or calls.identify(tool_input))[0]
    definition = agents.find(agent, snap.project)
    if definition is None and hook_input.get("kind") in ("workflow", "teammate"):
        # The engine makes these agents: a workflow stage, or a teammate role with no file
        # of its own. Neither names a model unless the script or the call does. A stand-in stays, as a
        # file the router can't read may still give the stage or teammate its model.
        definition = {"name": agent, "source": hook_input["kind"], "model": None}
    parent, (managed, project, unread), bound, main, asked = common or shared(hook_input, snap)
    # The mod says so. On the fallback, a named call from the main conversation without `isolation` launches
    # as a teammate only when agent teams are on (agent-teams.md); under -p it never does, which a hook can't see.
    name = tool_input.get("name")
    has_name = isinstance(name, str) and bool(name.strip()) and not tool_input.get("isolation") and not hook_input.get("agent_id")
    teammate = hook_input.get("kind") == "teammate" or (has_name and snap.options.agent_teams)
    own = tool_input.get("model") or (definition or {}).get("model")  # a version it names is the one its family's cap is for
    exact_family = reg.family(own, twins=False) if isinstance(own, str) and cfg.version(own, reg.family(own) or "") else None
    caps = {n: c for n in reg.models
            for c in [snap.allowed.effort_cap(reg, n, own if n == exact_family else snap.runs_as(n, spawned=True))] if c}
    # The main conversation's level: the mod reads it from the main loop's requests, a hook gets it as `effort`.
    # A nested call runs at its parent's effort instead, so it gets none.
    effort = hook_input.get("effort")
    level = hook_input.get("session_effort") or (effort.get("level") if isinstance(effort, dict) else None)
    session_effort = level if not hook_input.get("agent_id") and level in EFFORTS else None
    # Inside a subagent the hook's level is that subagent's, which a call it spawns runs at (the mod's is the main loop's).
    inside = effort.get("level") if hook_input.get("agent_id") and isinstance(effort, dict) else None
    spawner_effort = inside if inside in EFFORTS and not teammate else None
    turn = session.turn_effort(hook_input)
    turn_effort = (session_effort or turn) if turn else None  # the hook's level is the turn's, held to any cap
    workflow = hook_input.get("kind") == "workflow"
    usable, closed = _usable(tool_input, definition, snap, agent)
    if bound and not snap.options.cap:
        # With no cap the session bound holds a pick by name, so a family an alias variable or modelOverrides runs
        # above it isn't one.
        usable = [n for n in usable if not reg.stronger(snap.runs.get(n, n), max(n, bound, key=reg.strength))]
    suggested = (reg.rules.get(agent) or Rule()).suggested
    family = reg.family(suggested)
    listed = frozenset({family} if family in closed and suggested.lower() != family
                       and snap.allowed.lists_permit(reg, family, suggested) else ())
    blocked, doubtful = _blocked(reg, snap.allowed, ((definition or {}).get("model"), snap.options.subagent_model,
                                                     snap.options.workflow_model))
    found = router.Facts(agent=agent, tool_input=tool_input, usable=usable, closed=closed, blocked=blocked,
                         doubtful=doubtful, listed=listed,
                         definition=definition, parent=parent, near=snap.near_family, teammate=teammate, workflow=workflow,
                         session_effort=session_effort, spawner_effort=spawner_effort, turn_effort=turn_effort, effort_caps=caps,
                         effort_lock=snap.effort_lock,
                         lagging=snap.lagging, unsure=snap.unsure, held_out=snap.held_out, managed=managed, policy_unread=unread, project_pins=project,
                         bound=bound, session=main, asked=asked,
                         project_levels={} if bound or snap.options.cap else project_levels(snap),
                         runs=snap.runs, moved_by=snap.moved_by,
                         project_moves=snap.project_moves, unread=snap.unread, start=snap.start)
    # A workflow stage is never redone: its script decides what runs again, and a fan-out needs one model and effort.
    if workflow or not calls.marked_redo(tool_input):
        return found
    task = calls.task(tool_input)
    earlier = calls.last_run(hook_input.get("session_id"), task) if task else None
    earlier = _inherited(earlier, hook_input) if earlier else None
    if earlier:
        # A redo is no first run, so what it names is weighed as a redo would run it.
        redoes = replace(found, redoes=Level.parse(earlier.get("level")))
        if _asks_more(reg, _unmarked_run(redoes, snap), earlier):
            return redoes  # the caller picked a stronger lever itself
        # Claude names a model on every call, the redo included, so the same one named again must not repeat the run.
        return replace(found, earlier=earlier)
    named = _unmarked_run(found, snap)
    return replace(found, earlier=_inherited(named, hook_input), on_record=False) if named["level"] else found


def project_levels(snap: settings.Snapshot) -> dict:
    """For each registry model a project's effortLevel or modelSettings sets the session's level on, as the mod read the
    settings sources, that level and the one it has without the project's files (None where nothing else sets one)."""
    reg, found = snap.registry, snap.allowed.efforts
    if not any(layer for _, layer in found):
        found = allowlist.from_layers(settings.effort_layers(snap.project, snap.read)).efforts
    both, own = (Allowlist(None, None, False, False, efforts=tuple(e for e in found if keep(e[0])))
                 for keep in (lambda s: True, lambda s: s not in ("local", "project")))
    return {n: (w, o) for n in reg.models for i in [snap.runs_as(n, spawned=True)]
            for w, o in [(both.saved_effort(reg, n, i), own.saved_effort(reg, n, i))] if w != o}


def shared(hook_input: dict, snap: settings.Snapshot) -> tuple:
    """What every call one hook run decides has in common: the parent's model, the pin sources, the session bound, the
    main session's model and the model the person's prompt asked for."""
    reg, session_id = snap.registry, hook_input.get("session_id")
    if hook_input.get("parent_model"):
        # A mod's spawn event names the parent's effective model exactly, nested or not.
        parent = reg.family(hook_input["parent_model"]) or snap.placed(hook_input["parent_model"], not hook_input.get("agent_id"))
    elif hook_input.get("agent_id"):
        # Inside a subagent, an agent without a model runs on that subagent's model. Left unknown, so the pick is
        # always written onto the call; `Snapshot.parent_ids` reads the version its aliases run.
        parent = None
    else:
        parent = _main(snap, snap.session_model)
    main = _main(snap, snap.session_model) if hook_input.get("agent_id") else parent
    asked = reg.family(store.load_entry(settings.SWITCHES, session_id).get("named")) if isinstance(session_id, str) else None
    return (parent, _pin_sources(hook_input, snap), None if snap.options.cap else session_bound(snap, main, asked), main,
            asked)


def _main(snap: settings.Snapshot, model: str | None) -> str | None:
    """The main session's family: the model on record, else the one family availableModels leaves it; a model on record
    the registry can't place is the family the user's settings declare for it, else the session_family option's, else
    unknown."""
    return (snap.registry.family(model) if model else _one_family(snap)) or snap.placed(model, True)


def _one_family(snap: settings.Snapshot) -> str | None:
    """The registry family the main session runs when availableModels names that one alone, each entry by its name or a
    Claude ID: the list binds the session's model too, and a blocked one is refused or replaced at startup with the
    default (model-config.md, Restrict model selection), so the session runs a model the list permits."""
    reg, lists = snap.registry, snap.allowed
    bare = [e.strip().lower().split("[")[0] for e in lists.allow or ()]
    if not bare or any(e in allowlist.MODE_ALIASES or not (e in reg.models or re.search(r"(^|[./:])claude-", e)) for e in bare):
        return None
    found = {reg.family(e) for e in bare} - {e.strip().lower() for e in lists.deny or ()}
    return next(iter(found)) if len(found) == 1 and None not in found and reg.models[next(iter(found))].trusted else None


def _pin_sources(hook_input: dict, snap: settings.Snapshot) -> tuple[frozenset, frozenset, bool]:
    """The model and effort variables managed settings set, those a project's set and managed ones don't, and whether managed
    settings went unread: as the mod read the settings sources, else from the files (`settings.pin_sources`)."""
    def names(value: object) -> frozenset:
        return frozenset(p for p in value if p in settings.PINS) if isinstance(value, list) else frozenset()
    sent = [hook_input.get(key) for key in ("managed_pins", "project_pins", "policy_unread")]
    mod = isinstance(sent[1], list)
    # The mod reads only the folder the session is in now.
    earlier = [f for f in settings.folders(hook_input.get("session_id")) if f != str(snap.project)]
    files = settings.pin_sources(earlier if mod else [snap.project, *earlier], snap.read) if earlier or not mod else None
    if any(value is not None for value in sent):
        managed, unread = names(sent[0]), sent[2] is True
    else:
        managed, _, unread = files
    return managed, ((names(sent[1]) if mod else frozenset()) | (files[1] if files else frozenset())) - managed, unread


def session_bound(snap: settings.Snapshot, top: str | None, asked: str | None) -> str | None:
    """The main session's model `top`, or a stronger one the person's prompt named (`named`) or `min_tier` sets; None when
    the session's model isn't known."""
    reg, floor = snap.registry, snap.options.floor
    if floor and reg.stronger(floor, snap.runs.get(floor, floor)):
        # The floor's alias runs below it here, so the weakest model that runs at or above it stands in.
        floor = next((n for n in snap.usable if reg.models[n].trusted), floor)
    for other in (asked, floor):
        if top and other and reg.stronger(other, top):
            top = other
    return top


def named(snap: settings.Snapshot, prompt: object) -> None:
    """Keep the strongest model the person's prompts asked for this session, which a call may then run on with no cap set,
    and the newest folders the session's prompts came from (`settings.folders`)."""
    from . import intake, request
    wanted = request.asked_model(snap.registry, prompt) if intake.is_user_prompt(prompt) else None
    folder = str(snap.project)
    if not wanted and settings.folders(snap.session_id)[-1:] == [folder]:
        return

    def keep(entry: dict) -> None:
        if wanted and not snap.registry.stronger(entry.get("named"), wanted):
            entry["named"] = wanted
        seen = entry.get("folders") if isinstance(entry.get("folders"), list) else []
        entry["folders"] = [*(f for f in seen if isinstance(f, str) and f != folder), folder][-settings.FOLDERS_KEPT:]
    try:
        store.mutate_entry(settings.SWITCHES, snap.session_id, keep, max_age=settings.SWITCH_KEPT, patient=True)
    except OSError:
        pass


def _blocked(reg: Registry, lists: Allowlist, names: tuple) -> tuple[frozenset, frozenset]:
    """The names outside the registry the lists block, and those they may block, as named (model-config.md, Restrict
    model selection; Block specific models or versions). An entry matches the name or a prefix of it that a hyphen ends,
    in deniedModels as in availableModels, where an exact match takes the name and its dated ID only. The page doesn't
    say how letter case, a suffix such as [1m] or a provider's ID around an entry match, so those leave a name in doubt."""
    found = {n.strip() for n in names if isinstance(n, str) and n.strip() and not reg.family(n)} - {"inherit"}

    def page(entry: str, name: str, prefix: bool) -> bool:
        return name == entry or name.startswith(entry + "-") and bool(prefix or re.fullmatch(r"\d{8}", name[len(entry) + 1:]))

    def maybe(entry: str, name: str) -> bool:
        e, n = (s.lower().split("[")[0] for s in (entry, name))
        return bool(e and n) and any(re.search(rf"{start}{re.escape(a)}($|[-@:._/])", b)
                                     for a, b, start in ((e, n, "(^|[./:])"), (n, e, "[./:]")))
    allow, deny = lists.allow or (), lists.deny or ()
    # Blocked under every reading: no entry may permit it, or one surely denies it; under some: the reverse.
    sure = {n for n in found if (lists.allow is not None and not any(maybe(e, n) for e in allow))
            or any(page(e, n, True) for e in deny)}
    some = {n for n in found if (lists.allow is not None and not any(page(e, n, not lists.exact) for e in allow))
            or any(maybe(e, n) for e in deny)}
    return frozenset(sure), frozenset(some - sure)


def _usable(tool_input: dict, definition: dict | None, snap: settings.Snapshot, agent: str) -> tuple[list, frozenset]:
    """The usable models, plus the family of the exact ID that will run when only the lists close it and they permit the
    ID (a Mythos ID for Fable, which Claude Code runs as named), and the families the lists close for what runs. It opens
    nothing more: the session bound still holds it."""
    reg, usable, cap, floor = snap.registry, snap.usable, snap.options.cap, snap.options.floor
    # As the router reads them: the call's model, the user's rule's (a project's is only `suggested`), the agent's own,
    # then CLAUDE_CODE_SUBAGENT_MODEL.
    rule = reg.rules.get(agent) or Rule()
    named = (tool_input.get("model") or (rule.model if reg.family(rule.model) else None) or (definition or {}).get("model")
             or snap.options.subagent_model)
    family = reg.family(named)
    closed = frozenset(reg.models) - snap.permitted
    if family in closed and named.lower() != family and snap.allowed.lists_permit(reg, family, named):
        closed -= {family}
        # A family that health, the cap or the floor closed stays closed: only the lists' own verdict on the ID can reopen it.
        ran = snap.runs.get(named.strip().lower(), snap.runs.get(family, family))
        if (not (cap and reg.stronger(ran, cap)) and not (floor and reg.stronger(floor, ran))
                and snap.health.healthy(named)):
            return reg.by_strength([*usable, family]), closed
    return usable, closed


def _inherited(run: dict, hook_input: dict) -> dict:
    """A nested run with no effort on record ran at its parent's, which no hook input carries, so a redo moves to the
    next stronger model, not an effort step."""
    return {**run, "inherited": True} if hook_input.get("agent_id") and run.get("effort") not in EFFORTS else run


def _asks_more(reg: Registry, named: dict, earlier: dict) -> bool:
    """What a redo names for itself asks for more than the run it redoes: a stronger model, or the same at more
    effort on one that takes effort."""
    model, ran = reg.family(named.get("model")), reg.family(earlier.get("model"))
    levels = Level.parse(named.get("level")), Level.parse(earlier.get("level"))
    if not model or not ran or None in levels:
        return False
    if model != ran:
        return reg.stronger(model, ran)
    return not earlier.get("no_effort") and router.above(router.ran_at(named), router.ran_at(earlier))


def effort_at(effort: str | None, model: str | None, found: router.Facts, snap: settings.Snapshot) -> str | None:
    """The effort a call runs at as far as the router can tell: `router.runs_at`, else the session's level on
    the session's own model (https://code.claude.com/docs/en/model-config.md#effort-level-of-subagents-and-teammates)."""
    chosen = router.runs_at(effort, found.tool_input, found.definition, snap.options, found.teammate, found.spawner_effort,
                            found.turn_effort)
    return chosen or (found.session_effort if model and model == found.parent else None)


def _unmarked_run(found: router.Facts, snap: settings.Snapshot) -> dict:
    """What the call would run at without its mark; a marked redo with no finished run on record redoes that run, so a
    cap, pin or floor can't leave it on the same model and effort."""
    plain = router.decide(found, snap.registry, snap.options)
    model = plain["model"] or plain["was"]
    return {"level": plain["level"], "model": model, "effort": effort_at(plain["effort"], model, found, snap)}


def exact(snap: settings.Snapshot, decision: dict) -> str | None:
    """The exact model the caller, the agent or the user's rule named, which a rewrite keeps in place of its family's
    alias, since an alias can run an older model and drops a [1m] variant."""
    version = decision["version"]
    if decision["action"] != "rewrite" or not version:
        return None
    # Only the lists count: Claude Code maps a named ID through modelOverrides whether it is sent or left alone.
    permitted = snap.allowed.lists_permit(snap.registry, decision["model"], version) and snap.health.healthy(version)
    return version if permitted else None


def kept(snap: settings.Snapshot, decision: dict, facts: router.Facts) -> str | None:
    """The exact ID the hook leaves unwritten, which is only one that runs without being written: the call's own, the model
    of an agent file the plugin trusts, or the user's CLAUDE_CODE_SUBAGENT_MODEL. Any other, a rule's or a project's, is
    written as the alias. Where the call must name a model (`router.needs_model`), only an ID newer than what its alias
    runs stays unwritten, and none under a limit the user set or where Claude Code may still run a project file it read
    at its start (`_read_at_start`). There a project file's ID stays too, where it is one whole Claude ID."""
    version = exact(snap, decision)
    if not version:
        return None
    named, definition = facts.tool_input.get("model"), facts.definition or {}
    filed = not named and definition.get("model") == version and not agents.blind(definition)
    own = filed and definition.get("source") != "project"
    if router.needs_model(facts, snap.options, snap.registry):
        family = decision["model"]
        runs = cfg.version(snap.runs_as(family, sent=False, spawned=True) or "", family)
        variable = (version == snap.options.subagent_model and definition and not definition.get("model")
                    and not definition.get("inherits") and not agents.blind(definition)
                    and "CLAUDE_CODE_SUBAGENT_MODEL" not in facts.project_pins)
        if (snap.options.cap or snap.options.floor) or not () < runs < cfg.version(version, family):
            return None
        return version if (own or variable or filed and _whole(version, family)) and _read_at_start(facts, snap) else None
    return version if named == version or own else None


def _whole(model_id: str, family: str) -> bool:
    """Whether the ID is one Claude ID of `family` in a form a provider gives it, with no other text a second model could be in."""
    return bool(re.fullmatch(r"(arn:aws[\w-]*:bedrock:[\w-]*:\d*:inference-profile/)?([a-z-]{2,8}\.)?(anthropic\.)?"
                             rf"claude-{re.escape(family)}-\d{{1,2}}(-\d{{1,2}})?([-@]\d{{8}})?(-v\d+(:\d+)?)?(\[1m\])?", model_id))


def _read_at_start(facts: router.Facts, snap: settings.Snapshot) -> bool:
    """Whether the agent Claude Code read at its start is still the one found now. A project file that names a model must
    show it; any other counts as replaced only where a project's file or folder changed since."""
    own, began = facts.definition or {}, launch.started(os.environ.get("CLAUDE_PID"))
    if own.get("source") == "project" and own.get("model"):
        from . import skills  # a large module, which most calls don't need
        found = skills.agent_at_start(facts.agent, snap.project)
    elif began is None:
        return True
    else:
        found = agents.find(facts.agent, snap.project, every=True, after=began) or own
    return bool(found) and not agents.blind(found) and (found["source"], found["model"]) == (own["source"], own["model"])


def redo_note(decision: router.Decision) -> str | None:
    """What Claude reads after a redo that had no step left, so it doesn't send the same call again expecting more."""
    if not decision["no_step"]:
        return None
    at = f" at {decision['effort']}" if decision["effort"] else ""
    # It names the effort as the most usable, since the call may have named one the model doesn't take.
    return (f"This redo ran on {decision['model'] or decision['was'] or 'its model'}{at}, the strongest model and the most effort "
            "usable here, the same as the run it redoes.")


def decide(hook_input: dict, snap: settings.Snapshot, common: tuple | None = None) -> Spawn:
    """Decide one spawn, with `common` from `shared` when the hook run decides more than one. Writes nothing."""
    call = calls.identify(cfg.tool_input(hook_input))
    found = facts(hook_input, snap, call, common)
    return Spawn(hook_input, snap, call[1], found, router.decide(found, snap.registry, snap.options))


def naming(hook_input: dict, snap: settings.Snapshot, model: str, common: tuple) -> dict[str, router.Decision]:
    """How a call naming `model` would be decided now, for general-purpose, this plugin's agents and each agent a user
    rule sets a model for, with `common` from `shared`. Writes nothing."""
    ours = [f"{cfg.PLUGIN_NAME}:{p.stem}" for p in sorted((cfg.PLUGIN_ROOT / "agents").glob("*.md"))]
    ruled = [agent for agent, rule in snap.registry.rules.items() if snap.registry.family(rule.model)]
    return {agent: decide({**hook_input, "tool_input": {"subagent_type": agent, "model": model, "prompt": "",
                                                         "description": ""}}, snap, common).decision
            for agent in dict.fromkeys(["general-purpose", *ours, *ruled])}


def first_top(hook_input: dict, snap: settings.Snapshot, model: object = None) -> tuple[str | None, bool, str | None]:
    """What a first call of the main conversation naming the strongest usable model runs on with the first-run line held
    (the most a call that names no model gets, which the table's rows end at), whether that is under the session's model
    (`model`, else the recorded one), and what it runs on as it is (the most a call that names a model gets); Nones when
    the session's model isn't known. Writes nothing."""
    reg = snap.registry
    # The recorded model alone: a hook that reads the transcript reads it once.
    recorded = model if reg.family(model) else store.load_entry("sessions", hook_input.get("session_id")).get("model")
    if not reg.family(recorded):
        return None, False, None  # before `snap.usable`, so a session with no recorded model reads no allowlist or health
    snap = snap.with_parent(recorded)
    trusted = [n for n in snap.usable if reg.models[n].trusted]
    if not trusted:
        return None, False, None
    main = {**{k: v for k, v in hook_input.items() if k not in ("agent_id", "transcript_path")}, "parent_model": recorded}
    common = shared(main, snap)
    call = {"subagent_type": "general-purpose", "model": max(trusted, key=reg.strength), "prompt": "", "description": ""}
    hook = {**main, "tool_input": call}
    found = facts(hook, snap, calls.identify(cfg.tool_input(hook)), common)
    held = router.decide(replace(found, hold_named=True), reg, snap.options)
    named = router.decide(found, reg, snap.options)
    top = held["model"] or held["was"]
    return top, reg.stronger(reg.family(recorded), top), named["model"] or named["was"]


def record(spawned: Spawn, via: str, newest: str | None = None) -> None:
    """Write the spawn's ledger row and, unless it is denied or a workflow stage, its route; `via` is "mod" or "fallback"
    and `newest` the full ID the mod sends in place of the alias."""
    from . import ledger
    hook_input, decision = spawned.hook_input, spawned.decision
    session_id = hook_input.get("session_id")
    spawned.snap.settle()
    ledger.spawn(session_id, via, decision, kind=(hook_input.get("kind") or "subagent") if via == "mod" else None,
                 on_record=spawned.facts.on_record, fork=router.is_fork(spawned.facts.agent, spawned.facts.definition))
    # A stage has no Agent result to read its route, and a fan-out of them would push running calls' routes out.
    if decision["action"] != "deny" and not spawned.facts.workflow:
        try:
            _record(spawned, via, newest)
        except OSError:
            pass


def _record(spawned: Spawn, via: str, newest: str | None) -> None:
    hook_input, decision = spawned.hook_input, spawned.decision
    session_id = hook_input.get("session_id")
    # A fork runs on its conversation's model unless a file named fork takes its place, which this path can't tell.
    runs_on = None if router.is_fork(spawned.facts.agent, spawned.facts.definition) else decision["model"] or decision["was"]
    # A call the repeat guard passed through untouched: neither the pick nor the level applied.
    source = None if decision["repeat_of"] else decision["source"]
    rewrote = decision["action"] == "rewrite"
    facts = spawned.facts
    # The effort it runs at, whoever chose it, so a redo climbs from what ran.
    effort = effort_at(decision["effort"], runs_on, facts, spawned.snap)
    named = facts.tool_input.get("model") or (facts.definition or {}).get("model")
    reg = spawned.snap.registry
    # A full ID or a [1m] variant the call keeps is the caller's or the agent's own pick, not its family's.
    version = (named if (not rewrote or newest == named) and runs_on and isinstance(named, str)
               and reg.family(named) == runs_on
               and named.lower() not in (runs_on, *[a for a, t in reg.aliases.items() if t == runs_on]) else None)
    route = calls.Route(model=runs_on, sent=newest or (decision["model"] if rewrote else None),
                        level=Level.parse(decision["level"]), effort=effort, source=source, path=via,
                        was=decision["was"], version=version)
    spawn_id = hook_input.get("tool_use_id")
    calls.routed(session_id, spawned.key, route, spawn_id if isinstance(spawn_id, str) and spawn_id else None)
