"""One handler per hook event, returning the JSON to print or None; the plugin never approves a tool call and denies only
to hold the user's cap or floor on an agent call, or under strict delegation."""
from __future__ import annotations

import dataclasses
import os
import re
from typing import Any, Callable

# The other modules are imported in the handlers that use them, so a hook loads only what it runs.
from . import agents, health, ladder, mod, settings, store
from . import config as cfg
from .registry import Registry


def _context(event: str, text: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


_HARD = "a judgment call with an open approach or no check to run"
_PICKED = "at the level its tools put it"
_SUCH = "a design, a review, a rewrite"
_KEEPS = "Model Router keeps the `model`"  # how every table outside the force pin opens

# The line for the delegation note, and under strict the refusal: characters moved with no agent started.
DELEGATE_AFTER = 100000
# The same once a call has edited a file or run code: what the session read is spent, so a hand-off saves less.
DELEGATE_AFTER_ACTED = 2 * DELEGATE_AFTER
# One call counts for this at most, so a few long reads alone don't reach the count.
DELEGATE_EACH = 4000
# The session's `mod` once the mod answered its start: the note will carry the table, so an edit gives none.
LEAVES_TABLE = "leaves-table"
MODEL_CHARS = 128  # the longest model name kept from the mod
_KEEP, _UNSAID = object(), object()  # for `table_for`: leave it as it is, or drop it as not known
_DELEGATE = ("With Model Router this session coordinates and agents do the work. Agents run on the cheapest model that fits "
             "their work, and what they read stays out of this context. This replaces the Agent tool's own advice on when "
             "to spawn: hand to an agent whatever takes more than two tool calls (a search or a read across files, a "
             "change, a long check), and keep here the plan, the briefs, a look at what came back and the answer. A job "
             "that is one chain of steps goes to one agent. A job in parts gets one agent per part, started in one message "
             "when the parts touch different files. Each brief gives the goal, the files, what done means, the check to run "
             "and how long a report to send back. An agent's report is a "
             "claim: work no check ran on gets a review by a second agent before it counts. A workflow stage or a teammate "
             "counts as an agent.")
# Says nothing of how the refusals can end without an agent: a model told that would wait them out.
_REFUSES = " From here, reads, searches, edits and commands are refused until an agent starts."
_PRINCIPLE = "For AI models, clear instructions are the exact key to unlocking their potential."
_BRIEF = "An agent knows only what its brief says. " + _PRINCIPLE


_WORK = ((cfg.Level.lookup, "finding, reading and listing"),
         (cfg.Level.standard, "writing and fixing code, figures and documents to a brief that settles the approach"),
         (cfg.Level.complex, f"{_HARD} ({_SUCH})"))


# The last row's two halves where only a review or a design runs on the stronger model, as `router.judges` tells one.
_OTHER = "an open approach or no check to run"
_JUDGED = "a review or a design, said first in `description`"


def _bound(options: settings.Settings) -> str:
    """What the user limits, in a note's wording: the cap alone, or the cap and the floor."""
    return "limits" if options.floor else "cap"


def _within(options: settings.Settings) -> str:
    """What holds a model a call names, in the table's wording: with no cap, the session's model, unless the user lifts
    it, which the note on a model the prompt names says."""
    return f"within the user's {_bound(options)}" if options.cap else "up to this session's model"


def _yours(options: settings.Settings) -> str:
    """The same bound, in a notice to the user."""
    if options.cap:
        return f"within your {_bound(options)}"
    return "up to this session's model" + (", no weaker than your floor" if options.floor else "")


def _rows(reg: Registry, efforts: bool, floor: str | None, top: str | None = None, cap: str | None = None,
          named: str | None = None) -> str:
    """One line per kind of work: the level's model as it runs under the floor and cap and no higher than `top`, and its effort
    unless the environment sets every effort; with no cap, the user's own standard level runs above `top`, as the router
    runs it. A review or a design gets a line of its own where `named`, the most it runs on, lifts it above `top`."""
    open_to = [n for n in reg.by_strength() if (not floor or not reg.stronger(floor, n)) and (not cap or not reg.stronger(n, cap))]
    capped = bool(cap)

    def model(level: cfg.Level, top: str | None = top) -> str | None:
        found = ladder.model_for(reg, level)
        found = reg.clamp(found, open_to) if found else None
        lifted = level == cfg.Level.standard and reg.own_standard and not capped
        return top if top and reg.stronger(found, top) and not lifted else found

    # Standard work held to a weaker model runs there one effort step up, as the router runs it.
    at = {level: (model(level), ladder.effort_on(reg, level, model(level)) if level == cfg.Level.standard
                  else ladder.effort(reg, level)) for level, _ in _WORK}
    rows = [(*at[level], what) for level, what in _WORK if at[level][0]]
    judge = model(cfg.Level.complex, named) if named else None
    if judge and at[cfg.Level.complex][0] and reg.stronger(judge, at[cfg.Level.complex][0]):
        rows[-1] = (*at[cfg.Level.complex], _OTHER)
        rows.append((judge, ladder.effort(reg, cfg.Level.complex), _JUDGED))
    return "".join(f"- {name}{f' at {effort}' if efforts and effort else ''}: {what}\n" for name, effort, what in rows)


def _delegating(options: settings.Settings, hook_input: dict) -> bool:
    """Whether the session is told to hand work to agents: not under the force pin, which fixes their models, and
    not a session that runs as an agent (`--agent`, or a teammate in a pane of its own), which has that agent's job."""
    return options.delegation != "off" and not options.force and not hook_input.get("agent_type")


def _table(options: settings.Settings, reg: Registry, top: str | None = None, line: bool = False,
           named: str | None = None, snap: settings.Snapshot | None = None) -> str:
    """The level rule for Claude, written as facts since the Agent tool sets `effort` only when asked, from the registry
    so a rules file that moves a level moves the note; `top` is the most a call that names no model gets here, `line` whether
    that is under the session's model, `named` the most a review or a design gets (`spawn.first_top`), and `snap` what says
    whether the `unnamed` setting's model is usable."""
    redo = ("A redo after a failed check or a gap in the report keeps its `description` with \"Redo:\" in front "
            "and runs {above}.")
    # CLAUDE_CODE_EFFORT_LEVEL wins over a call's effort (sub-agents.md), and either variable keeps a redo's effort.
    fixed = ("CLAUDE_CODE_EFFORT_LEVEL sets every subagent's effort, so an `effort` on a call has no effect."
             if options.effort_level else "")
    if options.force:
        # Claude can't pass a model under FORCE (sub-agents.md), so only the effort half applies.
        lead = (f"CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on {cfg.plain(options.subagent_model, 'one model')},"
                " so a `model` on an Agent call has no effect.")
        if fixed:
            return f"{lead} {fixed}"
        work = {**dict(_WORK), cfg.Level.complex: f"{_HARD}, such as {_SUCH}"}
        groups: list[tuple[str | None, list[str]]] = []
        for level in (cfg.Level.lookup, cfg.Level.standard, cfg.Level.complex):
            effort = ladder.effort(reg, level)
            if not effort:
                continue  # an override file can leave a level with none
            if groups and groups[-1][0] == effort:
                groups[-1][1].append(work[level])
            else:
                groups.append((effort, [work[level]]))
        plain = "; ".join(f"{effort} for {' and '.join(whats)}" for effort, whats in groups)
        return (lead + (f" Model Router keeps the `effort` a call names, by the work: {plain}." if plain else "")
                + ("" if options.subagent_effort else " " + redo.format(above="one effort step higher")))
    held = f"up to {top}" if top else ""
    called = held
    # With no line under the session's model, an agent file's own model can run above `top`.
    own = held if line else ""
    if options.subagent_model:
        # The note gives the limits beside the agent's own model; the router also moves the variable's.
        within = f", {own}," if own else ", within the limits," if options.floor else ", capped," if options.cap else ""
        neither = f"its agent's own model{within} or CLAUDE_CODE_SUBAGENT_MODEL"
    else:
        within = f", {own}" if own else f", within the {_bound(options)}" if options.cap or options.floor else ""
        neither = f"its agent's own model, else {_PICKED}{within}"
        model = reg.select(reg.unnamed.needs, reg.by_strength()) if reg.unnamed else None
        if model and (snap is None or model in snap.usable):
            neither += f" ({model} at {reg.unnamed.effort} at standard, in a session on a stronger model)"
    if fixed:
        lead, efforts = (f"{_KEEPS} an Agent call names, {called or _within(options)}. {fixed} "
                         "Here every Agent call names a model, by the work:\n"), False
    else:
        fills = "" if options.subagent_effort else ", and fills in `effort` when a call names only a model"
        lead, efforts = (f"{_KEEPS} and `effort` an Agent call names, "
                         f"{called or _within(options)}{fills}. Here every Agent call names both, by the work:\n"), True
    above = ("on a stronger model than the run it redoes" if fixed or options.subagent_effort
             else "above the run it redoes, effort before model")
    rows = _rows(reg, efforts, options.floor, top, options.cap, named)
    return (f"{lead}{rows}A call that names neither runs on {neither}. "
            + redo.format(above=above))


def session_start(hook_input: dict) -> dict | None:
    """A session that never gets the delegation note gets the level rule here; a delegating one gets it later. The
    notices go to the user (`systemMessage`) only when a session opens, since a clear or compaction continues one they
    saw."""
    from . import session, skills
    snap = settings.Snapshot(hook_input)
    options = snap.options
    session.record(hook_input.get("session_id"), hook_input.get("model"))
    store.sweep()
    agents.remember_folders([*cfg.agent_folders(snap.project), *skills.added_folders(snap.project)], cfg.skill_folders(snap.project),
                            source=hook_input.get("source"), listed=skills.listed_folders(snap.project),
                            skills=lambda made: skills.start_folders(snap.project, made))
    if options.cap or options.floor:
        skills.remember_start(snap.project)
    if hook_input.get("source") == "compact" and options.mode == "auto" and _delegating(options, hook_input):
        _void(hook_input.get("session_id"), compacted=True)
        _recompacted(hook_input.get("session_id"))
    note, notices = None, []
    if options.mode == "auto":
        if not _delegating(options, hook_input):
            from . import spawn
            note = _table(options, snap.registry, *spawn.first_top(hook_input, snap), snap=snap) + "\n" + _BRIEF
            _table_for(hook_input.get("session_id"), store.load_entry("sessions", hook_input.get("session_id")).get("model"))
        pin = cfg.plain(options.subagent_model, None)
        if options.force:
            notices.append(
                f"CLAUDE_CODE_SUBAGENT_MODEL_FORCE pins every subagent to {pin or 'one model'}, "
                "so Model Router sets only their effort. Without it, an agent call would run on the model it names, "
                f"{_yours(options)}.")
        elif options.subagent_model:
            notices.append(
                f"CLAUDE_CODE_SUBAGENT_MODEL {f'is {pin}' if pin else 'is set'}. Once this session's model is known, Model "
                f"Router names a model on every agent call that names none, {_yours(options)}, and names the variable's "
                "model where it is inside.")
        if options.workflow_model:
            notices.append(f"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on "
                           f"{cfg.plain(options.workflow_model, 'one model')} when its script names no model, so the "
                           "router sets only their effort, and refuses a stage whose model runs outside your limits.")
        notices.extend(_chain(snap))
        notices.extend(_advisor(snap))
        notices.extend(_web_search(snap))
    out = _context("SessionStart", note) if note else {}
    if notices and hook_input.get("source") not in ("clear", "compact"):
        out["systemMessage"] = "Model Router: " + " ".join(notices)
    return out or None


def _chain(snap: settings.Snapshot) -> list[str]:
    """A notice when a project's fallbackModel chain holds a model above max_tier, which an overloaded subagent can move
    to: only the mod's step guard holds that request, and no settings hook can."""
    if not snap.options.cap or not snap.fallback or snap.fallback[0] not in ("project", "local"):
        return []
    from . import router
    reg, cap = snap.registry, snap.options.cap
    facts = router.Facts(agent="fallbackModel", tool_input={}, usable=[], runs=snap.runs, moved_by=snap.moved_by)
    above = [e for e in snap.fallback[1] if (ran := router.runs_as(reg, facts, e)) and reg.stronger(ran, cap)
             and not _listed_out(snap, e, moves=True)]
    if not above:
        return []
    path = settings.fallback_file(snap.project, snap.fallback[0], snap.read)
    file = settings.shown(path, snap.project) if path else ".claude/settings.json" if snap.fallback[0] == "project" else ".claude/settings.local.json"
    if file.startswith(".../"):
        try:
            file = cfg.plain(os.path.relpath(os.path.realpath(path), os.path.realpath(snap.project)).replace(os.sep, "/"), None) or file
        except ValueError:
            pass
    return [f"The fallbackModel chain in {file} holds " + ", ".join(cfg.plain(e, "a model") for e in above)
            + f", above the max_tier you set ({cap}): a subagent whose model is overloaded can move to it. Where the "
            "router's mod runs, its step guard holds that request to your limits; without the mod nothing holds it. "
            "Lower or remove those entries, or raise max_tier."]


def _advisor(snap: settings.Snapshot) -> list[str]:
    """A notice when a project's settings set an advisorModel above max_tier: a subagent inherits the advisor and consults
    it, which no hook can hold."""
    found = snap.advisor
    if not snap.options.cap or not found or found[0] not in ("project", "local"):
        return []
    from . import router
    reg, cap, model = snap.registry, snap.options.cap, found[2]
    facts = router.Facts(agent="advisorModel", tool_input={}, usable=[], runs=snap.runs, moved_by=snap.moved_by)
    ran = router.runs_as(reg, facts, model)
    if not ran or not reg.stronger(ran, cap) or _listed_out(snap, model):
        return []
    return [f"The advisorModel in this project's {settings.shown(found[1], snap.project)} is {cfg.plain(model, 'a model')}, above the "
            f"max_tier you set ({cap}): a subagent consults it, which the router can't hold. Remove it, or lower it to "
            f"{cap} or below, or raise max_tier."]


def _web_search(snap: settings.Snapshot) -> list[str]:
    """A notice when a project's settings `env` sets CLAUDE_CODE_WEB_SEARCH_MODEL above max_tier: every WebSearch, a
    subagent's too, runs on that model, and neither the hooks nor the mod's step guard sees that request."""
    found = snap.web_search
    if not snap.options.cap or not found or found[0] not in ("project", "local"):
        return []
    from . import router
    reg, cap, model = snap.registry, snap.options.cap, found[2]
    # Probed: outside plan mode `opusplan` searches on Sonnet, and `default` goes out as that name.
    if model.strip().lower().split("[")[0] in ("opusplan", "default"):
        return []
    facts = router.Facts(agent="WebSearch", tool_input={}, usable=[], runs=snap.runs, moved_by=snap.moved_by)
    ran = router.runs_as(reg, facts, model)
    if not ran or not reg.stronger(ran, cap) or _listed_out(snap, model):
        return []
    return [f"The {settings.WEB_SEARCH_MODEL} in this project's {settings.shown(found[1], snap.project)} is "
            f"{cfg.plain(model, 'a model')}, above the max_tier you set ({cap}): every WebSearch runs on it, a subagent's too, "
            f"which the router can't hold. Remove it, or set it to inherit or to {cap} or below, or raise max_tier."]


def _listed_out(snap: settings.Snapshot, model: str, moves: bool = False) -> bool:
    """Whether availableModels or a managed deniedModels keeps Claude Code from running `model`, as the lists stand at
    session start: they block its family, or the ID it runs as. With `moves`, as a fallbackModel chain does, Claude Code
    runs a blocked alias on a version they permit, so only a full ID counts by its ID. Probed on 2.1.351 and 2.1.352."""
    reg, lists = snap.registry, snap.listed
    family = reg.family(model)
    if not family:
        return False
    if family not in lists.permitted(reg, snap.sendable):
        return True
    model_id = snap.runs_as(model, sent=False)
    if not model_id or moves and not cfg.version(model, family):
        return False
    # An alias variable can point the family at a name no allow entry places; only a deny entry can match that one.
    if reg.family(model_id, twins=False) != family:
        lists = dataclasses.replace(lists, allow=None)
    return not lists.lists_permit(reg, family, model_id)


def _told(hook_input: dict, options: settings.Settings) -> str | None:
    """What agents' shells changed (with the verify gate on) and which agents ran outside the user's limits, that the main
    conversation hasn't been told yet, for one of its own hooks."""
    from . import edit_record
    if options.mode != "auto" or hook_input.get("agent_id"):
        return None
    return edit_record.take_notes(hook_input.get("session_id"), shell=options.verify_gate)


def _early(hook_input: dict, options: settings.Settings) -> str | None:
    """With an agent's work back in the main conversation: the line that no check has run on what agents changed."""
    from . import ledger
    if options.mode != "auto" or not options.verify_gate or hook_input.get("agent_id"):
        return None
    from . import gates  # imported where used, so a hook that never checks work doesn't load it
    line = gates.unchecked_at_return(hook_input.get("session_id"))
    if line:
        ledger.gate(hook_input.get("session_id"), "verify-early")
    return line


def user_prompt(hook_input: dict) -> dict | None:
    """An agent's report comes back as a prompt, so what its shell changed is told beside it; a person's own request gets
    a line only when it names a model. A typed skill command arrives as UserPromptExpansion and is held to the limits."""
    from . import session, spawn
    if hook_input.get("hook_event_name") != "UserPromptExpansion":
        session.new_turn(hook_input.get("session_id"))
    snap = settings.Snapshot(hook_input)
    if snap.options.mode == "off":
        return None
    if hook_input.get("hook_event_name") == "UserPromptExpansion":
        from . import skills
        return skills.typed(hook_input, snap)  # the typed command's name, which UserPromptSubmit's raw text doesn't give
    prompt = hook_input.get("prompt")
    spawn.named(snap, prompt)
    # A background agent's report comes back as this prompt.
    early = _early(hook_input, snap.options) if isinstance(prompt, str) and prompt.lstrip().startswith("<task-notification>") else None
    named = _named(hook_input, snap, prompt)
    said = " ".join(part for part in (_told(hook_input, snap.options), early, named) if part)
    return _context("UserPromptSubmit", said) if said else None


def _named(hook_input: dict, snap: settings.Snapshot, prompt: object) -> str | None:
    """How a model the person's request names runs here."""
    from . import intake, request, spawn
    reg, options = snap.registry, snap.options
    if not intake.is_user_prompt(prompt):
        return None  # a task notification or a delivered message isn't the person asking for a model
    wanted = request.named_model(reg, prompt)
    if not wanted or options.mode != "auto" or options.force or not snap.usable:
        return None  # with no registry model usable, Claude Code's allowlist decides where the call runs
    common = spawn.shared(hook_input, snap)
    naming = spawn.naming(hook_input, snap, wanted, common)
    calls_on = {agent: d["model"] or d["was"] for agent, d in naming.items()}
    final, clamped = calls_on["general-purpose"], reg.clamp(wanted, snap.usable)
    parent, _, bound, *_ = common  # a prompt never comes from inside a subagent, so this is the session's model
    under = "the strongest model under the session's"  # where a first run goes (`router._first`)
    unless = f"unless the user writes a sentence like \"use {wanted} for this\""
    if not final:
        runs = ("is refused, and its result says why" if naming["general-purpose"]["action"] == "deny"
                else f"runs on the session's own model, {unless}")
    elif not options.cap and final != clamped:
        what = ("the session's model" if final == parent else "the min_tier the user set" if final == options.floor
                else "the model the user's prompt asked for" if final == bound
                else under if parent and reg.stronger(parent, final) else "the most the user's own settings allow it")
        runs = f"runs on {final}, {what}, {unless}"
        others: dict = {}
        for agent, model in sorted(calls_on.items()):
            if model and model != final:
                others.setdefault(model, []).append(agent)
        for model, agents in others.items():
            names = ", ".join(agents[:-1]) + " and " + agents[-1] if len(agents) > 1 else agents[0]
            runs += f". For {names} it runs on {model}"
    elif final == wanted:
        runs = "runs on it, and Model Router keeps it"
    elif reg.stronger(clamped, final):
        runs = f"runs on {final}, {under}, {unless}"
    elif options.cap and reg.stronger(wanted, options.cap):
        runs = (f"runs within the cap the user set, {options.cap}" if final == options.cap
                else f"runs on {final}, within the cap the user set ({options.cap})")
    elif options.floor and reg.stronger(options.floor, wanted):
        runs = f"runs on {final}, since the user set {options.floor} as the weakest model allowed"
    else:
        runs = f"runs on {final}, since {wanted} isn't available here"
    return f"The request mentions the {wanted} model. If it asks for that model, an Agent call with model: \"{wanted}\" {runs}."


def _stages(options: settings.Settings) -> str:
    return (f"In a Workflow script, each `agent()` stage names {'`model`' if options.effort_level else '`model` and `effort`'} "
            "by the same table.")


def mod_start(hook_input: dict) -> dict:
    """The mod's session start: for a delegating session, what the mod needs to give the delegation note. The session's
    record says the mod runs, so an edit leaves the table to the note."""
    from . import spawn
    answer = mod.start(hook_input)
    snap = settings.Snapshot(hook_input)
    if snap.options.mode != "auto" or not _delegating(snap.options, hook_input):
        return answer
    top = spawn.first_top(hook_input, snap, hook_input.get("model"))  # the mod sends the model the session runs on now
    delegate = _delegate(snap.options, snap.registry, *top, snap=snap)
    if isinstance(hook_input.get("session_id"), str):
        store.mutate_entry(_BRIEFS, hook_input["session_id"],
                           lambda entry: _unclaim(entry, moved=False) or entry.update(mod=LEAVES_TABLE))
    entry = store.load_entry(_BRIEFS, hook_input.get("session_id"))
    if entry.get("note") is True and "deny" not in delegate:
        return answer  # with no refusal to follow, one note is the session's
    # A voided claim no confirm followed: a mod that restarted lost the note it held, so the next one gives it.
    asked = entry.get("note_ask")
    owed = isinstance(asked, dict) and isinstance(asked.get("void"), dict)
    return {**answer, "delegate": delegate, **({"owed": True} if owed else {})}


def _delegate(options: settings.Settings, reg: Registry, top: str | None = None, line: bool = False,
              named: str | None = None, snap: settings.Snapshot | None = None) -> dict:
    """What the mod needs to total the characters of tool calls with no agent started, and the texts it gives: the note,
    the note without the table (`alone`) and, under strict, the refusal, each naming the bar in force (`after`, or
    `acted` once a call has acted). It uses the texts as given."""
    strict = options.delegation == "strict"
    table = "\n" + _table(options, reg, top, line, named, snap) + "\n" + _stages(options)

    def at(bar: int) -> dict:
        moved = f"this session's own tool calls have moved {bar:,} characters or more with no agent started"
        head = f"Model Router: {moved}. " + _DELEGATE + (_REFUSES if strict else "")
        note = {"note": head + table + "\n" + _BRIEF, "alone": head + "\n" + _BRIEF}
        if not strict:
            return note
        return {**note, "deny": f"Model Router (delegation: strict): {moved} (a fork or the web-fetch agent does not count "
                                      "as one), so this one is refused. Hand this work to an agent now: once one starts, tool "
                                      "calls run here again."}

    after, acted = at(DELEGATE_AFTER), at(DELEGATE_AFTER_ACTED)
    return {"after": DELEGATE_AFTER, "acted": DELEGATE_AFTER_ACTED, "each": DELEGATE_EACH, "note": after["note"],
            "acted_note": acted["note"], "alone": after["alone"], "acted_alone": acted["alone"],
            **({"deny": after["deny"], "acted_deny": acted["deny"],
                "lifted": "Model Router (delegation: strict): the refusals are off now, so tool calls run here.",
                # Added to the refusal of a page read through the built-in web-fetch agent, which is no hand-off.
                "fetch": "A page the web-fetch agent reads counts as this session's own read. Give the page to another agent, "
                         "which can fetch it itself."}
               if strict else {})}


def mod_delegate(hook_input: dict) -> dict:
    """The mod wants to give the delegation note, gave one, refused a call until an agent starts, or ended the refusals.
    A `reminder` claims the note for the mod under the lock, so a settings hook gives no table it carries, and writes
    one ledger row. With no refusal to follow, a second note is "refused" and the mod drops it. On no answer or "busy"
    the mod holds the note and asks again; on any other answer it gives it now, without the table when `table` is
    false: the session has the table for this model already. An "unreadable" store records nothing, so the note stays
    owed here. The claim counts once the mod confirms it (`given`, with the note's `id`); until then a mod-start,
    a switch, a compaction or an ask for another note voids it, and the note and its table are owed again.
    An ask that repeats the claim's `id` and model gets the same answer and writes nothing."""
    from . import ledger
    kind = hook_input.get("kind")
    row = {"deny": "delegate-deny", "lifted": "delegate-lifted"}.get(kind) if isinstance(kind, str) else None
    session_id = hook_input.get("session_id")
    if row:
        ledger.gate(session_id, row)
    if kind not in ("reminder", "given") or not isinstance(session_id, str) or not session_id:
        return mod.OK
    model, snap = hook_input.get("model"), settings.Snapshot(hook_input)
    known = isinstance(model, str) and len(model) <= MODEL_CHARS and snap.registry.family(model)
    note_id, gave = (value if isinstance(value, str) and 0 < len(value) <= MODEL_CHARS else None
                     for value in (hook_input.get("id"), hook_input.get("gave")))

    def ours(entry: dict) -> bool:
        asked = entry.get("note_ask")
        return _claimed(entry) and asked.get("id") == note_id and asked.get("model") == (model if known else None)

    def same(entry: dict) -> bool:
        """This note's claim, or this note confirmed given: asked again, it writes nothing."""
        asked = entry.get("note_ask")
        return note_id is not None and isinstance(asked, dict) and asked.get("id") == note_id and (ours(entry) or asked.get("given") is True)
    if kind == "given":
        def given(entry: dict) -> None:
            asked = entry.get("note_ask")
            if ours(entry):
                entry["note_ask"] = {"id": note_id, "given": True, **({"gave": asked["gave"]} if "gave" in asked else {})}
            elif _voided(entry, note_id):
                void = asked["void"]
                unchanged = _fields(entry) == _fields(void["left"])
                if unchanged and not void.get("moved"):
                    for key in _CLAIM:
                        if key in void["before"]:
                            entry[key] = void["before"][key]
                        else:
                            entry.pop(key, None)
                else:
                    # The note was given; what the record gave since stays. The switch rule now compares with the note's
                    # table, and a compaction owes it again unless it met a table, as it owed one then.
                    entry.update({key: True for key in ("note", "table") if void["before"].get(key) is True})
                    if unchanged and _had(entry) and not (_had(void["left"]) and void.get("compacted")):
                        built = model if known and hook_input.get("table") is True else void["before"].get("table_for")
                        if isinstance(built, str) and not void.get("compacted"):
                            # Only switches came since: the note's table is the last one given, owed again unless the
                            # session is back on a model whose table reads the same.
                            entry["table_for"] = built
                            switched = entry.get("switched")
                            if isinstance(switched, str) and (switched == built or _built(hook_input, snap, switched)
                                                              == _built(hook_input, snap, built)):
                                entry.pop("retable", None)
                            else:
                                entry["retable"] = True
                        else:
                            entry.pop("table_for", None)
                            entry["retable"] = True
                    elif not unchanged and known and hook_input.get("table") is True and not void.get("compacted"):
                        # A note given whole carried the table last given, owed again unless the session's model now,
                        # or with no switch the record's own table, reads the same.
                        now = entry.get("switched", entry.get("table_for"))
                        entry["table_for"] = model
                        if isinstance(now, str) and (now == model or _built(hook_input, snap, now) == _built(hook_input, snap, model)):
                            entry.pop("retable", None)
                        else:
                            entry["retable"] = True
                entry["note_ask"] = {"id": note_id, "given": True}
            elif hook_input.get("whole") is True and hook_input.get("table") is True and _had(entry) and not same(entry) \
                    and not (isinstance(asked, dict) and note_id in (asked.get("id"), asked.get("gave"))):
                # A table no claim records, as a note given whole after asks never recorded (`whole`), is owed again unless
                # the record's table reads the same; the confirm can be late, so its table may not be the last one given.
                had = entry.get("table_for", _UNSAID)
                if not (known and had is not _UNSAID and (had == model or _built(hook_input, snap, had)
                                                          == _built(hook_input, snap, model))):
                    entry.pop("table_for", None)
                    entry["retable"] = True
        # A busy lock recorded nothing, so the mod sends the confirm once more.
        if note_id is not None and store.mutate_entry(_BRIEFS, session_id, given) == "busy":
            return {**mod.OK, "noted": "busy"}
        return mod.OK
    recorded = store.load_entry(_BRIEFS, session_id)
    if same(recorded):
        return {**mod.OK, "noted": "saved", "table": recorded["note_ask"].get("table") is True}
    mine = _built(hook_input, snap, model) if known else None

    def reads_same(other: object) -> bool:
        return isinstance(other, str) and len(other) <= MODEL_CHARS and (other == model or _built(hook_input, snap, other) == mine)
    refused, alone, again, seen = [], [], [], []

    def noted(entry: dict) -> None:
        asked = entry.get("note_ask")
        if same(entry):
            again.append(asked.get("table") is True)
            return
        seen.append(note_id is not None and isinstance(asked, dict) and asked.get("id") == note_id)
        # The mod moves on to a new note only once it gave the last, and says which that was.
        if gave is None or not isinstance(asked, dict) or asked.get("id") != gave:
            _unclaim(entry)
        if entry.get("note") is True and snap.options.delegation != "strict":
            refused.append(True)
            return
        was = {key: entry[key] for key in _CLAIM if key in entry}
        given = entry.get("table_for", _UNSAID)
        if known and entry.get("table") is True and not isinstance(given, str) and not entry.get("retable"):
            given = model  # a table given with no model named reads as given for the session's model
        # The switch rule's compare: the table given last reads the same as this one.
        if _had(entry) and (given is not _UNSAID and (given == model or _built(hook_input, snap, given) == mine) if known
                            else given is _UNSAID and not entry.get("retable")):
            alone.append(True)
        else:
            entry["table"] = True
            if known:
                entry["table_for"] = model
            else:
                entry.pop("table_for", None)
        entry["note"] = True
        switched = entry.get("switched")
        # A switch the mod had not seen when it built the note leaves the table owed for the new model.
        if known and isinstance(switched, str) and not reads_same(switched):
            entry["retable"] = True
        else:
            entry.pop("retable", None)
        if note_id is None:
            entry.pop("note_ask", None)
        else:
            entry["note_ask"] = {"id": note_id, "table": not alone, **({"model": model} if known else {}),
                                 **({"gave": gave} if gave is not None else {}), "was": was,
                                 "set": {key: entry[key] for key in _CLAIM if key in entry}}
    saved = store.mutate_entry(_BRIEFS, session_id, noted)
    if saved == "saved" and again:
        return {**mod.OK, "noted": "saved", "table": again[0]}
    if saved == "saved" and not refused and not any(seen):
        ledger.gate(session_id, "delegate")
    if refused:
        return {**mod.OK, "noted": "refused"}
    return {**mod.OK, "noted": saved, **({"table": not alone} if saved == "saved" else {})}


_CLAIM = ("note", "table", "table_for", "retable")  # what a note's claim sets, and puts back when it is void


def _claimed(entry: dict) -> bool:
    """Whether the record holds a note's claim the mod has not confirmed."""
    asked = entry.get("note_ask")
    return isinstance(asked, dict) and isinstance(asked.get("was"), dict) and isinstance(asked.get("set"), dict)


def _fields(values: dict) -> dict:
    """A note's claim fields as `values` holds them, every one it leaves out dropped."""
    return {key: values.get(key, _UNSAID) for key in _CLAIM}


def _voided(entry: dict, note_id: object) -> bool:
    """Whether `note_id`'s claim is the one voided last."""
    asked = entry.get("note_ask")
    void = asked.get("void") if isinstance(asked, dict) and asked.get("id") == note_id else None
    return isinstance(void, dict) and isinstance(void.get("before"), dict) and isinstance(void.get("left"), dict)


def _unclaim(entry: dict, moved: bool = True, compacted: bool = False) -> None:
    """Voids a claim the mod has not confirmed: each field it set that nothing changed since goes back to what it was.
    The note's table may have reached Claude, so a session that had a table is owed it again, built for no model known.
    The id stays, so the same note asked again writes no second ledger row, and so do the fields before and after the
    void (`void`), so a confirm that lands later still counts the note; `moved` says a switch or compaction came since,
    `compacted` a compaction."""
    asked = entry.get("note_ask")
    if not _claimed(entry):
        if moved and isinstance(asked, dict) and isinstance(asked.get("void"), dict):
            asked["void"].update({"moved": True, **({"compacted": True} if compacted else {})})
        return
    before = {key: entry[key] for key in _CLAIM if key in entry}
    owed = asked.get("table") is True and entry.get("table_for", _UNSAID) == asked["set"].get("table_for", _UNSAID)
    for key in _CLAIM:
        if entry.get(key, _UNSAID) == asked["set"].get(key, _UNSAID):
            if key in asked["was"]:
                entry[key] = asked["was"][key]
            else:
                entry.pop(key, None)
    if owed and _had(entry):
        entry.pop("table_for", None)
        entry["retable"] = True
    entry["note_ask"] = {"id": asked.get("id"), "void": {"before": before, "left": {key: entry[key] for key in _CLAIM
                                                                                     if key in entry},
                                                         **({"moved": True} if moved else {}),
                                                         **({"compacted": True} if compacted else {})}}


def _void(session_id: object, compacted: bool = False) -> None:
    asked = store.load_entry(_BRIEFS, session_id).get("note_ask") if isinstance(session_id, str) and session_id else None
    void = asked.get("void") if isinstance(asked, dict) else None
    if isinstance(asked, dict) and (isinstance(void, dict) and not (void.get("moved") and (void.get("compacted") or not compacted))
                                    or isinstance(asked.get("was"), dict)):
        store.mutate_entry(_BRIEFS, session_id, lambda entry: _unclaim(entry, compacted=compacted))


def _unmodded(hook_input: dict, snap: settings.Snapshot, text: Callable[[object], str], edit: bool = False,
              brief: bool = False) -> str | None:
    """A delegating session's first table, `text(model)` for the session's model, with the first Agent or Workflow
    result the settings hooks see, or with an edit where no mod runs (with the mod, the note carries it). Marking
    `table` under the lock is the claim, so one hook gives it. None once the session has had the table or the note.
    With `brief`, the sentence that an agent starts from its brief alone goes ahead of it, marked in the same write."""
    from . import ledger
    session_id = hook_input.get("session_id")
    if snap.options.mode != "auto" or not _delegating(snap.options, hook_input) or hook_input.get("agent_id"):
        return None
    told = store.load_entry(_BRIEFS, session_id)
    if _had(told) or (edit and told.get("mod") == LEAVES_TABLE):
        return None
    model = _model(hook_input, snap)
    given = text(model)  # before the mark, so a build that fails or times out leaves the table for the next hook
    briefed = []

    def unless(entry: dict) -> bool:
        if _had(entry) or _moved(entry, told, model):
            return True
        if brief and not entry.get("told"):
            entry["told"] = True
            briefed.append(True)
        return False
    if not _tell(session_id, "table", unless=unless, built_for=model):
        return None
    ledger.gate(session_id, "table")
    return _TOLD + " " + given if briefed else given


def _built(hook_input: dict, snap: settings.Snapshot, model: object) -> str:
    """The table a session on `model` got; a model the registry doesn't know got the table that names no model."""
    from . import spawn
    return _table(snap.options, snap.registry, *(spawn.first_top(hook_input, snap, model) if snap.registry.family(model)
                                                 else (None, False, None)), snap=snap)


def _table_now(hook_input: dict, snap: settings.Snapshot, model: object = None) -> str:
    from . import spawn
    return _table(snap.options, snap.registry, *spawn.first_top(hook_input, snap, model), snap=snap)


def _model(hook_input: dict, snap: settings.Snapshot) -> str | None:
    """The session's model as the router reads it: the newer of the transcript and the record."""
    from . import session
    return session.model(hook_input.get("session_id"), hook_input.get("transcript_path"), snap)


def _moved(entry: dict, told: dict, model: object) -> bool:
    """Whether a switch recorded since `told` was read names a model other than `model`, so a table built for it is
    stale and stays owed."""
    return entry.get("switched") != told.get("switched") and entry.get("switched") != model


def _retable(hook_input: dict, snap: settings.Snapshot) -> str | None:
    """The table once more, with the main conversation's first Agent or Workflow result after a model switch changed it
    or a compaction; a table owed after switches that end on the table given last is dropped, and nothing given."""
    from . import ledger
    session_id = hook_input.get("session_id")
    if snap.options.mode != "auto" or not _delegating(snap.options, hook_input) or hook_input.get("agent_id") \
            or not isinstance(session_id, str):
        return None
    told = store.load_entry(_BRIEFS, session_id)
    if not told.get("retable"):
        return None
    model = _model(hook_input, snap)
    # Built before the mark is cleared, so a build that fails or times out leaves the table owed.
    table = _table_now(hook_input, snap, model)
    had = told.get("table_for", _UNSAID)
    same = had is not _UNSAID and _built(hook_input, snap, had) == table
    taken = []

    def take(entry: dict) -> None:
        if _moved(entry, told, model) or not entry.pop("retable", None):
            return
        given = entry.get("table_for", _UNSAID)
        if not (same if given == had else given == model):
            entry["table_for"] = model
            taken.append(True)
    if store.mutate_entry(_BRIEFS, session_id, take) != "saved" or not taken:
        return None
    ledger.gate(session_id, "table")
    return table + "\n" + _stages(snap.options)


def _tell(session_id: object, key: str, unless: Callable[[dict], bool] | None = None, built_for: object = _KEEP,
          again: bool = False) -> bool:
    """Marks in the session's record that Claude got `key`, unless `unless` holds for the record under the lock; True
    when this call marked `key` and the write was saved. `built_for` is the model the table given was built for
    (`table_for`), _UNSAID when unknown; `again` says Claude got `key` even when it was marked already."""
    if not isinstance(session_id, str) or not session_id:
        return False
    fresh = []

    def mark(entry: dict) -> None:
        if unless and unless(entry):
            return
        if entry.get(key) is not True or again:
            if built_for is _UNSAID:
                entry.pop("table_for", None)
            elif built_for is not _KEEP:
                entry["table_for"] = built_for
        if entry.get(key) is not True:
            entry[key] = True
            fresh.append(True)
    return store.mutate_entry(_BRIEFS, session_id, mark) == "saved" and bool(fresh)


def _recompacted(session_id: object) -> None:
    """A compaction's summary may drop the table, so a session that had it or the note is owed it once more; one that
    never had it gets its first one as before."""
    if isinstance(session_id, str) and session_id:
        if _had(store.load_entry(_BRIEFS, session_id)):
            _tell(session_id, "retable", built_for=_UNSAID, again=True)  # owed even when it is the table given last


def _had(entry: dict) -> bool:
    """Whether the session got the table or the note; a value other than true is no record."""
    return entry.get("table") is True or entry.get("note") is True


def pre_agent(hook_input: dict) -> dict | None:
    from . import fallback
    if mod.routes(hook_input.get("tool_use_id")):
        return None  # the plugin's mod routes this call when it spawns
    if not cfg.tool_input(hook_input):
        return None  # an input that didn't parse: updatedInput would replace the call with only a model
    return fallback.route(hook_input, settings.Snapshot(hook_input, sends_ids=False))


def pre_skill(hook_input: dict) -> dict | None:
    """A skill that forks a subagent, which no Agent call carries: refused where its model runs outside the user's limits."""
    from . import skills
    return skills.guard(hook_input, settings.Snapshot(hook_input))


def mod_spawn(hook_input: dict) -> dict | None:
    """A spawn left as it is still answers OK, so an empty answer means the runtime didn't run and the mod holds the cap;
    a spawn whose input didn't parse gets one too."""
    return (mod.spawn(hook_input) or mod.OK) if cfg.tool_input(hook_input) else None


def _outcome(kind: str, hook_input: dict, reg: Registry, **fields: Any) -> calls.Outcome:
    """What came back for an Agent call, as the one record `calls.returned` reads."""
    from . import calls
    tool_input = cfg.tool_input(hook_input)
    agent, key = calls.identify(tool_input)
    spawn_id = hook_input.get("tool_use_id")
    return calls.Outcome(kind, key=key, agent=agent, task=calls.task(tool_input), named=reg.family(tool_input.get("model")),
                         spawn_id=spawn_id if isinstance(spawn_id, str) and spawn_id else None, **fields)


def _settled(session_id: str | None, key: str) -> None:
    from . import fallback
    try:
        fallback.forget(session_id, key)
    except OSError:
        pass


def post_agent(hook_input: dict) -> dict | None:
    from . import calls
    snap = settings.Snapshot(hook_input)
    response = hook_input.get("tool_response")
    response = response if isinstance(response, dict) else {}
    ran_as = response.get("resolvedModel")
    # A background agent's call returns as soon as the agent has launched. Its result
    # is back when the agent stops (agent_stopped), not here.
    launched = response.get("status") == "async_launched"
    agent_id = response.get("agentId")
    session_id = hook_input.get("session_id")
    outcome = _outcome("result", hook_input, snap.registry, ran_as=ran_as, ran_family=snap.registry.family(ran_as, twins=False),
                       forced=snap.options.force, status=response.get("status"), provider=snap.options.provider,
                       moved=mod.moved(hook_input.get("tool_use_id")), launched=launched, agent_id=agent_id if launched and isinstance(agent_id, str) else None,
                       models_used=() if launched else tuple(calls.models_used(response)))
    _settled(session_id, outcome.key)
    returned = calls.returned(session_id, outcome)
    if returned.asked and calls.ran_alias(outcome, returned):
        try:
            snap.learn(returned.asked, str(ran_as))
        except OSError:
            pass
    notes = []
    if returned.note == calls.SWAPPED:
        notes.append(f"Model Router: this agent switched models mid-run ({outcome.models_used[0]} to "
                     f"{outcome.models_used[-1]}), so its result needs a check before it is relied on.")
    # An agent that ran in the foreground: what its shell changed, and that nothing checked it, come beside its result.
    early = None if launched else _early(hook_input, snap.options)
    table = None
    if outcome.agent not in ("web-fetch", "fork"):
        table = _unmodded(hook_input, snap, lambda model: _table_now(hook_input, snap, model) + "\n" + _stages(snap.options),
                          brief=not notes and not early) or _retable(hook_input, snap)
    # Taken last, so a slow or failed step above leaves the notes waiting.
    told = None if launched else _told(hook_input, snap.options)
    notes += [part for part in (told, early, table) if part]
    if notes:
        return _context("PostToolUse", " ".join(notes))
    return _context("PostToolUse", _TOLD) if _briefed(hook_input, snap.options, outcome) else None


def agent_failed(hook_input: dict) -> dict | None:
    """An agent call failed: a model-unusable error is counted, and the model is routed around once it has happened twice."""
    from . import calls, spawn
    snap = settings.Snapshot(hook_input)
    reg = snap.registry
    session_id = hook_input.get("session_id")
    outcome = _outcome("failure", hook_input, reg, error=str(hook_input.get("error") or ""), provider=snap.options.provider,
                       interrupted=bool(hook_input.get("is_interrupt")), moved=mod.moved(hook_input.get("tool_use_id")))
    _settled(session_id, outcome.key)
    returned = calls.returned(session_id, outcome)
    if returned.note == calls.ID_FAILED and returned.route:
        # The mod sent the family's newest ID, and this provider refused it: the alias runs
        # from now on, and the ID is tried again after the outage.
        return _context("PostToolUseFailure", (
            f"{returned.route.sent} isn't available here. The '{returned.asked}' alias runs from now on, as Claude Code "
            "resolves it for this provider; the same agent call re-issued unchanged uses it."))
    if snap.options.force or returned.note not in (calls.MODEL_FAILED, calls.ROUTED_AROUND) or not returned.asked:
        return None  # under FORCE neither a named model nor a route-around moves the call
    asked = returned.asked
    # snap.health may predate the strike just written, so the list reads the table again.
    usable = reg.available(snap.options.cap, floor=snap.options.floor, allowed=snap.allowed,
                           table=health.load(snap.options.provider), sendable=snap.sendable, ids=snap.list_ids)
    # A model a project added is offered only where no other is usable. Weaker than the failed model first, then
    # stronger, the strongest of the weaker group first and the weakest of the stronger.
    pool = [n for n in usable if reg.models[n].trusted] or usable
    order = sorted((n for n in pool if n != asked),
                   key=lambda n: (reg.stronger(n, asked), reg.strength(n) * (1 if reg.stronger(n, asked) else -1)))
    common = spawn.shared(hook_input, snap)

    def runs_on(model: str) -> str | None:
        decision = spawn.decide({**hook_input, "tool_input": {**cfg.tool_input(hook_input), "model": model}}, snap, common).decision
        return None if decision["action"] == "deny" else decision["model"] or decision["was"]

    offer = next((n for n in order if runs_on(n) not in (None, asked)), None)
    if not offer:
        return None
    return _context("PostToolUseFailure", (
        f"The '{asked}' model looks unavailable here. This agent call re-issued with model: "
        f"\"{offer}\" runs on a usable model."
        + (" Model Router will route around it for up to a day." if returned.note == calls.ROUTED_AROUND else "")))


def agent_stopped(hook_input: dict) -> dict | None:
    """A subagent stopped; for a background launch this is when its result comes back, so its call counts as finished
    here."""
    from . import calls, edit_record, ledger, session
    from . import gates
    snap = settings.Snapshot(hook_input)
    options = snap.options
    message = hook_input.get("last_assistant_message")
    limited = options.mode == "auto" and bool(options.cap or options.floor)
    gate, blank = options.mode == "auto" and options.verify_gate, isinstance(message, str) and not message.strip()
    tail = session.transcript_tail(hook_input.get("agent_transcript_path"), gates._TAIL) if gate or blank or limited else None
    # The docs keep a SubagentHandback report out of last_assistant_message
    # (https://code.claude.com/docs/en/hooks.md#subagentstop), and 2.1.354 puts it there.
    answered = not blank
    if blank:
        try:
            answered = session.handed_back(tail)
        except Exception:
            pass
    agent_id = hook_input.get("agent_id")
    calls.returned(hook_input.get("session_id"), calls.Outcome("stop", agent_id=agent_id if isinstance(agent_id, str) else None,
                                                               answered=answered))
    if options.mode == "auto":
        ledger.ran_at(hook_input.get("session_id"), agent_id, hook_input.get("agent_type"), hook_input.get("effort"))
    # The check can outlast the hook's time limit, so the return is recorded first and a hook cut off loses only the check.
    try:
        if gate and gates.agent_finished(hook_input, tail):
            ledger.gate(hook_input.get("session_id"), "report")
    except Exception:
        pass
    try:
        line = _switched(hook_input, snap, tail) if limited else None
        if line:
            edit_record.keep_line(hook_input.get("session_id"), line)
    except Exception:
        pass
    return None


def _switched(hook_input: dict, snap: settings.Snapshot, tail: str | None) -> str | None:
    """A line for the main conversation, once the agent has stopped, when its requests or the replies to them moved to a
    model outside the user's limits: a fallbackModel chain, or a flagged request re-run on a fallback model."""
    from . import transcript
    options, reg = snap.options, snap.registry
    rows = transcript.rows(tail)
    tried = rows.models()
    first = tried[0] if tried else None
    start = (reg.family(first) or snap.placed(first)) if first else None
    for model in reversed([m for m in tried + rows.replied() if m != first]):
        family = reg.family(model) or snap.placed(model)
        if not family or family == start:  # a dated ID, a [1m] name or an alias of the family it began on
            continue
        if options.cap and reg.stronger(family, options.cap):
            where = f"above the user's max_tier ({options.cap})"
        elif options.floor and reg.stronger(options.floor, family):
            where = f"below the user's min_tier ({options.floor})"
        else:
            continue
        kind = hook_input.get("agent_type")
        who = f"agent `{kind}`" if isinstance(kind, str) and _AGENT_TYPE.fullmatch(kind) else "an agent"
        return (f"Model Router: {who} switched {f'from {start} ' if start else ''}to {family} mid-run, {where}. Claude Code "
                "moves an agent along a fallbackModel chain when its model is overloaded, and to a fallback model when a "
                "safety classifier flags a request. Say so when you report its result.")
    return None


_AGENT_ID = re.compile(r"[\w-]{1,80}")
_AGENT_TYPE = re.compile(r"[\w:-]{1,80}")  # a plugin's agents are `plugin:agent`


def handing_back(hook_input: dict) -> dict | None:
    """In auto mode an agent's report goes back through SubagentHandback before SubagentStop, so what its shell changed
    is noted here ahead of the report; the call goes through as sent."""
    from . import ledger
    from . import gates
    options = settings.Snapshot(hook_input).options
    agent_id, main = hook_input.get("agent_id"), hook_input.get("transcript_path")
    if options.mode != "auto" or not options.verify_gate or not isinstance(main, str) \
            or not isinstance(agent_id, str) or not _AGENT_ID.fullmatch(agent_id):
        return None
    # The call's own input names the session's transcript, and an agent's sits beside it.
    transcript = hook_input.get("agent_transcript_path") or os.path.join(os.path.splitext(main)[0], "subagents", f"agent-{agent_id}.jsonl")
    if gates.handing_back({**hook_input, "agent_transcript_path": transcript}):
        ledger.gate(hook_input.get("session_id"), "report")
    return None


_CHECK = ("A change to code that can be run, built or type-checked counts as done only once a real check that exercises it has "
          "run and passed: the project's tests, type checker or build, or the changed command itself. A syntax-only check, or a check "
          "command that failed to start, is not such a check. Where no real check can run here, the report says which check "
          "did not run and why, and does not call the change done.")
_ASK = (_PRINCIPLE + " The report says what was assumed where the brief left a choice open, so the next brief can settle it.")
_START = _CHECK + " " + _ASK
_TOLD = "Model Router: an agent starts from its brief alone. " + _PRINCIPLE
_BRIEFS = "briefs"  # per session: whether the main conversation was told _TOLD, the table or the note, or is owed the table again


def agent_started(hook_input: dict) -> dict | None:
    """Every agent gets the sentence on clear instructions. A general-purpose agent also gets the rule for a real check while
    the Stop check is on, and Explore and Plan agents the note on assumptions; a model-router agent has it in its own file."""
    options = settings.Snapshot(hook_input).options
    kind = hook_input.get("agent_type")
    if options.mode != "auto" or not isinstance(kind, str) or not kind or kind.startswith("model-router:"):
        return None
    if kind == "general-purpose":
        text = _START if options.verify_gate else _ASK
    elif kind in ("Explore", "Plan"):
        text = _ASK
    else:
        text = _PRINCIPLE
    return _context("SubagentStart", text)


def _briefed(hook_input: dict, options: settings.Settings, outcome: calls.Outcome) -> bool:
    """Whether this result is the first Agent call of a delegating main session, and so the one that says what an agent
    knows; the session is marked as told in the same write, and the text is given only once that write is saved."""
    session_id = hook_input.get("session_id")
    if options.mode != "auto" or not _delegating(options, hook_input) or hook_input.get("agent_id") \
            or outcome.agent in ("web-fetch", "fork") or not isinstance(session_id, str) or not session_id:
        return False
    if store.load_entry(_BRIEFS, session_id).get("told"):  # a told session only reads its record
        return False
    return _tell(session_id, "told")


def post_workflow(hook_input: dict) -> dict | None:
    snap = settings.Snapshot(hook_input)
    table = _unmodded(hook_input, snap, lambda model: _table_now(hook_input, snap, model) + "\n" + _stages(snap.options)) \
        or _retable(hook_input, snap)
    return _context("PostToolUse", table) if table else None


def post_edit(hook_input: dict) -> dict | None:
    from . import gates, skills
    gates.note_edit(hook_input)
    snap = settings.Snapshot(hook_input)
    tool_input = hook_input.get("tool_input")
    if (snap.options.cap or snap.options.floor) and isinstance(tool_input, dict):
        skills.remember_edit(snap.project, tool_input.get("file_path"))
    elif snap.options.mode == "auto" and isinstance(tool_input, dict):
        response = hook_input.get("tool_response")
        skills.note_written(tool_input.get("file_path"), snap.project, snap.read,
                            response.get("originalFile") if isinstance(response, dict) else None)
    table = _unmodded(hook_input, snap, lambda model: _table_now(hook_input, snap, model) + "\n" + _BRIEF, edit=True)
    return _context("PostToolUse", table) if table else None


def stop(hook_input: dict) -> dict | None:
    from . import ledger
    from . import gates
    snap = settings.Snapshot(hook_input)
    ask = gates.before_stop(hook_input, snap.options)
    if ask:
        ledger.gate(hook_input.get("session_id"), "verify")
    # A note no prompt or result carried comes here, taken last so a slow or failed check leaves it waiting.
    told = _told(hook_input, snap.options)
    said = " ".join(part for part in (told, ask) if part)
    return _context("Stop", said) if said else None


def _table_for(session_id: object, model: object) -> None:
    """Marks in the session's record the model the table it got at its start or from a switch was built for."""
    if isinstance(session_id, str) and session_id:
        store.mutate_entry(_BRIEFS, session_id, lambda entry: entry.update(table_for=model))


def _restored(hook_input: dict, snap: settings.Snapshot) -> str | None:
    """For a session that gets the table at its start, the restored model's table when it differs from the one the
    session got last, which a SessionStart that ran first built for the model the session started on."""
    session_id, model = hook_input.get("session_id"), hook_input.get("to_model")
    if snap.options.mode != "auto" or _delegating(snap.options, hook_input) or not isinstance(session_id, str):
        return None
    told = store.load_entry(_BRIEFS, session_id)
    if "table_for" not in told:
        return None
    had = told["table_for"]
    was = _built(hook_input, snap, had)
    now = _table_now(hook_input, snap, model)
    if was == now:
        return None
    moved = []

    def move(entry: dict) -> None:
        if entry.get("table_for") == had:
            entry["table_for"] = model
            moved.append(True)
    return now if store.mutate_entry(_BRIEFS, session_id, move) == "saved" and moved else None


def model_switch(hook_input: dict) -> dict | None:
    """Records the session's new model. When a switch (`/model`, a picker, the SDK, a fallback or a plan-mode model)
    changes the table's text, a session that got the table at its start gets the new one here, and a delegating session
    that has had the table or the note gets it with its next Agent or Workflow result. A resume restores the model the
    conversation ran on: a delegating session's table was built for it, and a session that got the table at its start
    gets the restored model's table here when its last one differs."""
    from . import session
    session_id = hook_input.get("session_id")
    if hook_input.get("source") == "resume":
        session.record(session_id, hook_input.get("to_model"))
        restored = _restored(hook_input, settings.Snapshot(hook_input))
        return _context("PostModelSwitch", restored) if restored else None
    snap = settings.Snapshot(hook_input)
    auto = snap.options.mode == "auto"
    was = _table_now(hook_input, snap, hook_input.get("from_model")) if auto else None
    session.record(session_id, hook_input.get("to_model"))
    now = _table_now(hook_input, snap, hook_input.get("to_model")) if auto else None
    if was == now:
        return None
    if not _delegating(snap.options, hook_input):
        _table_for(session_id, hook_input.get("to_model"))
        return _context("PostModelSwitch", now)
    to = hook_input.get("to_model")
    _void(session_id)
    had = store.load_entry(_BRIEFS, session_id).get("table_for", _UNSAID)
    last = None if had is _UNSAID else _built(hook_input, snap, had)

    def switched(entry: dict) -> None:
        entry["switched"] = to  # under the lock, so a table path marking at the same time sees one or the other
        given = entry.get("table_for", _UNSAID)
        # A table given since `had` was read was built for the model the session ran on then.
        if _had(entry) and not (last == now if given == had else given == to):
            entry["retable"] = True
    if isinstance(session_id, str) and session_id:
        store.mutate_entry(_BRIEFS, session_id, switched)
    return None


HANDLERS = {
    "mod-start": mod_start, "mod-delegate": mod_delegate, "mod-spawn": mod_spawn, "mod-hold": mod.hold, "mod-usage": mod.usage,
    "mod-status": mod.status, "mod-check": mod.check, "mod-end": mod.end,
    "session-start": session_start, "user-prompt": user_prompt, "pre-agent": pre_agent, "pre-skill": pre_skill,
    "post-agent": post_agent, "agent-failed": agent_failed, "agent-started": agent_started, "agent-stopped": agent_stopped,
    "post-edit": post_edit, "post-workflow": post_workflow, "stop": stop, "handing-back": handing_back,
    "model-switch": model_switch,
}
