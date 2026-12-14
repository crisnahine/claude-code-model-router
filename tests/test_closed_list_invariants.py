"""What runs when availableModels and deniedModels close models, held over a seeded sample of calls: sessions, max_tier,
every set of closed models, the model a call names, agents from every source (some naming a model outside the registry,
some inherit), a project's rules, floors and settings, the user's own values, managed settings, first runs and redos.
What Claude Code runs for an answer is worked out here from the docs, never by the router: `claude_runs` follows
sub-agents.md (Choose a model; When an allowlist blocks a subagent model) and `shut` model-config.md (Restrict model
selection; Block specific models or versions).

(A) The router never sends a model the lists close; a closed model runs only as Claude Code's fallback.
(B) Nothing the router names is above the bound: max_tier, else the session's model, which the user's own choices (their
rule, an agent file of theirs or a plugin's, their CLAUDE_CODE_SUBAGENT_MODEL) and a redo's run raise to their own model.
(C) With no bound known, what runs with a project's values is never a stronger model than what runs with every project
value removed, nor on the same model a higher effort or one that is set where the other is not; the session's model and
a model outside the registry compare equal only to themselves.
(D) With no bound known, closing models never makes a named model run that is stronger than what runs with the lists
open, or, where either is outside the registry, other than it. A call the router leaves as it is that runs what it runs
left as it is without the project's values runs what it runs without the plugin, so D doesn't hold it.
Where the page doesn't say whether a list entry matches a name outside the registry (letter case, a suffix, a provider's
ID around the entry), each invariant holds whichever way Claude Code reads it."""
from __future__ import annotations

import collections
import dataclasses
import itertools
import random
import unittest

from support import Level, Rule, allowlist, cfg, health, ladder, router, settings, spawn

REG = cfg.shipped()
ORDER = ["haiku", "sonnet", "opus", "fable"]
EFFORTS = list(cfg.EFFORTS)
VAR, FORCE = "CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE"
SESSION, GATEWAY = "the session's model", "my-gateway-model"
# Gateway names whose match against a list entry the page leaves open: a suffix, a provider's ID around it.
WIDE, WRAPPED = "my-gateway-model[1m]", "vendor/my-gateway-model"
OPEN = (None, None)  # no availableModels, no deniedModels
# availableModels and deniedModels as pairs, some naming only part of the registry, the gateway model, a prefix of it
# that a hyphen ends, or the gateway model in other letter case.
LISTS = [OPEN, (("fable",), None), (("opus", "fable"), None), (("haiku",), None), (("sonnet", GATEWAY), None),
         (None, (GATEWAY,)), (None, ("haiku",)), (("haiku", "sonnet"), None), (None, ("my-gateway",)),
         (("sonnet", "my-gateway"), None), (None, ("My-Gateway-Model",)), (("sonnet", "MY-GATEWAY-MODEL"), ("haiku",))]


def matches(entry: str, name: str, loose: bool) -> bool:
    """model-config.md: an entry matches the name, or a prefix of it that a hyphen ends. Loose, it also ignores letter
    case and a bracketed suffix, and matches an entry inside a provider's ID."""
    if loose:
        entry, name = entry.lower().split("[")[0], name.lower().split("[")[0]
        name = name.rsplit("/", 1)[-1]
    return name == entry or name.startswith(entry + "-")


def standing(name: str, lists: tuple) -> str:
    """"blocked" or "open" where every reading agrees, else "doubt"."""
    allow, deny = lists
    if name in ORDER:
        return "blocked" if (allow is not None and name not in allow) or (deny is not None and name in deny) else "open"
    shuts = {(allow is not None and not any(matches(e, name, loose) for e in allow))
             or (deny is not None and any(matches(e, name, loose) for e in deny)) for loose in (False, True)}
    return "doubt" if len(shuts) == 2 else "blocked" if shuts.pop() else "open"


def shut(name: str, lists: tuple, doubts: frozenset = frozenset()) -> bool:
    """An allowlist blocks any name it doesn't list; a deny list blocks the names it lists (model-config.md). `doubts`
    are the names in doubt that this reading blocks."""
    found = standing(name, lists)
    return found == "blocked" or found == "doubt" and name in doubts


def claude_runs(sent: str | None, agent: dict, variable: str | None, force: bool, lists: tuple,
                doubts: frozenset = frozenset()) -> str:
    """sub-agents.md: under CLAUDE_CODE_SUBAGENT_MODEL_FORCE the variable; for the built-in Explore and Plan the call's
    model; else the first set of the call's model, the agent file's (inherit is the session's) and the variable; else the
    session's. A blocked choice runs the variable if it is set and not blocked, else the session's model."""
    if force:
        chain = [variable]
    elif agent["source"] == "builtin" and agent["name"] in ("Explore", "Plan"):
        chain = [sent]
    else:
        chain = [sent, SESSION if agent.get("inherits") else agent.get("model"), variable]
    picked = next((m for m in chain if m), SESSION)
    return next(m for m in (picked, variable, SESSION) if m == SESSION or (m and not shut(m, lists, doubts)))


def definition(kind: str, model: str | None) -> dict:
    if kind in ("builtin", "Explore", "Plan"):
        return {"source": "builtin", "name": "general-purpose" if kind == "builtin" else kind, "model": None, "effort": None}
    if kind == "implementer":
        return {"source": "plugin", "name": "model-router:implementer", "model": "sonnet", "effort": None, "inherits": False}
    if kind == "architect":
        return {"source": "plugin", "name": "model-router:architect", "model": "opus", "effort": "high", "inherits": False,
                "tools": ["Read", "Grep", "Glob"]}
    return {"source": kind, "name": f"{kind}-agent", "model": None if model == "inherit" else model,
            "inherits": model == "inherit", "effort": None, "tools": None, "disallowed": None}


@dataclasses.dataclass(frozen=True)
class Call:
    session: str | None
    cap: str | None
    lists: tuple  # availableModels and deniedModels
    named: str | None  # the model the call names
    agent: str  # builtin, Explore, Plan, implementer, architect, or the source of an agent file: user, plugin or project
    agent_model: str | None  # what that agent file names: a registry model, the gateway model or inherit
    project: str | None  # rule (a model), level, var or force: what a project's settings set
    project_model: str
    own: str | None  # rule or var: what the user's own settings set
    own_model: str
    run: tuple | None  # the model and effort of the run a redo redoes
    managed: str | None = None  # the model managed settings set CLAUDE_CODE_SUBAGENT_MODEL to


def facts(call: Call, lists: tuple, project: bool = True, asks: bool | None = None) -> tuple:
    """The facts, registry and settings for `call` under `lists`; without `project`, every value a project controls
    left out. A redo of a call that asks for more than the run it redoes runs as named, as `spawn.facts` decides."""
    agent = definition(call.agent, call.agent_model)
    if not project and call.agent == "project":
        agent["model"], agent["inherits"] = None, False
    rule = Rule(model=call.own_model if call.own == "rule" else None,
                suggested=call.project_model if project and call.project == "rule" else None,
                floor=Level.complex if project and call.project == "level" else None)
    reg = dataclasses.replace(REG, rules={agent["name"]: rule}) if rule != Rule() else REG
    pinned = project and call.project in ("var", "force")
    value = (call.project_model if pinned else call.own_model if call.own == "var" else call.managed)
    env = settings.Settings(cap=call.cap, subagent_model=value, force=pinned and call.project == "force")
    pins = frozenset({VAR, *([FORCE] if call.project == "force" else [])}) if pinned else frozenset()
    closed = frozenset(m for m in ORDER if shut(m, lists))
    blocked, doubtful = spawn._blocked(REG, allowlist.Allowlist(lists[0], lists[1], False, False), (agent["model"], value))
    usable = [m for m in REG.available(call.cap, table=health.Health()) if m not in closed]
    tool_input = {"subagent_type": agent["name"], "prompt": "x", "description": "Redo: x" if call.run else "x",
                  **({"model": call.named} if call.named else {})}
    found = router.Facts(agent=agent["name"], tool_input=tool_input, usable=usable, closed=closed, blocked=blocked,
                         doubtful=doubtful, definition=agent, parent=call.session, bound=None if call.cap else call.session,
                         session=call.session, project_pins=pins,
                         managed=frozenset({VAR}) if call.managed and value == call.managed else frozenset())
    if call.run:
        earlier = {"model": call.run[0], "level": ladder.rung(REG, call.run[0], call.run[1]).value, "effort": call.run[1]}
        if asks is None:
            plain = router.decide(dataclasses.replace(found, tool_input={**tool_input, "description": "x"}), reg, env)
            model = reg.family(plain["model"] or plain["was"])
            asks = plain["action"] != "deny" and bool(model and plain["level"]) and (
                reg.stronger(model, call.run[0]) if model != call.run[0]
                else router.above(router.ran_at({"effort": plain["effort"]}), router.ran_at(earlier)))
        found = (dataclasses.replace(found, redoes=Level.parse(earlier["level"])) if asks
                 else dataclasses.replace(found, earlier=earlier))
    return found, reg, env, asks


def calls(seed: int = 7):
    """Every session, max_tier, set of closed models, named model and run; the rest drawn, more draws where no bound is
    known, where a project's values and closed lists could raise a call. Then, with no bound known, every agent file and
    variable over every closed set and named model; and agent files naming a model outside the registry or inherit,
    lists naming only part of the registry, project rules and floors, and a variable from each source."""
    rng = random.Random(seed)
    sets = [s for size in range(len(ORDER) + 1) for s in itertools.combinations(ORDER, size)]
    runs = [None] + [(m, e) for m in ORDER for e in ("low", "medium", "high")]
    for session, cap, closed, named, run in itertools.product([None, *ORDER], [None, *ORDER], sets, [None, *ORDER], runs):
        for _ in range(1 if session or cap else 6):
            agent = rng.choice(["builtin", "Explore", "Plan", "implementer", "architect", "user", "project"])
            project = rng.choice([None, "rule", "level", "var", "force"])
            own = rng.choice([None, "rule", "var"])
            if project in ("var", "force") and own == "var":
                own = None
            yield Call(session, cap, closing(closed), named, agent, rng.choice(ORDER), project, rng.choice(ORDER), own,
                       rng.choice(ORDER), run)
    for agent, model, closed, named, var in itertools.product(
            ["project", "user", "plugin"], [None, *ORDER], [s for s in sets if 0 < len(s) < len(ORDER)], [None, *ORDER],
            [None, ("var", "haiku"), ("var", "opus"), ("own", "haiku"), ("own", "opus")]):
        project, own = (var[1], None) if var and var[0] == "var" else (None, var[1] if var else None)
        yield Call(None, None, closing(closed), named, agent, model, "var" if project else None, project or "haiku",
                   "var" if own else None, own or "haiku", None)
    for (agent, model), named, lists, var, project in itertools.product(
            [("user", GATEWAY), ("project", GATEWAY), ("plugin", GATEWAY), ("user", "inherit"), ("project", "inherit"),
             ("project", "opus"), ("builtin", None), ("Explore", None), ("Plan", None), ("user", WIDE),
             ("project", WRAPPED)], [None, "haiku", "opus"], LISTS,
            [None, ("own", "fable"), ("var", "fable"), ("managed", "haiku"), ("own", GATEWAY)],
            [None, ("rule", "opus"), ("level", "opus")]):
        source, value = var or (None, "haiku")
        kind = "var" if source == "var" else project[0] if project else None
        yield Call(None, None, lists, named, agent, model, kind, value if source == "var" else project[1] if project else "haiku",
                   "var" if source == "own" else None, value, None, value if source == "managed" else None)


def closing(closed: tuple) -> tuple:
    """An availableModels list that closes `closed` and leaves the rest of the registry open."""
    return (tuple(m for m in ORDER if m not in closed), None) if closed else OPEN


def runs_on(decision: dict) -> str | None:
    return None if decision["action"] == "deny" else decision["model"] or decision["was"]


def stronger(a: str, b: str) -> bool:
    return ORDER.index(a) > ORDER.index(b)


def sent(decision: dict, tool_input: dict) -> str | None:
    """The model the call carries to Claude Code: the answer's, none where the answer sends it with none, else the
    caller's."""
    if decision["action"] == "rewrite" and decision["model"]:
        return decision["model"]
    if decision["model"] is None and decision["no_model"]:
        return None
    return tool_input.get("model")


def what_runs(decision: dict, found: router.Facts, env: settings.Settings, lists: tuple,
              doubts: frozenset = frozenset()) -> tuple | None:
    """The model and effort Claude Code runs the answer on; None when the spawn is refused."""
    if decision["action"] == "deny":
        return None
    model = claude_runs(sent(decision, found.tool_input), found.definition, env.subagent_model, env.force, lists, doubts)
    return model, decision["effort"] or found.tool_input.get("effort") or found.definition.get("effort")


def above(ran: tuple, than: tuple, effort: bool = True) -> bool:
    """Whether `ran` may run above `than`: a stronger model, another model where either is outside the registry or the
    session's, or on the same model an effort that is neither the same nor lower."""
    if ran[0] != than[0]:
        return not (ran[0] in ORDER and than[0] in ORDER and stronger(than[0], ran[0]))
    return effort and ran[1] != than[1] and not (ran[1] in EFFORTS and than[1] in EFFORTS
                                                 and EFFORTS.index(ran[1]) < EFFORTS.index(than[1]))


def broken(call: Call) -> list:
    """The invariants `call` breaks."""
    found, reg, env, asks = facts(call, call.lists)
    out = router.decide(found, reg, env)
    bad = []
    everything = found.closed >= set(ORDER)  # the one state the router steps aside in
    if out["action"] == "deny" and not any(m in out["reason"] for m in ORDER):
        bad.append("refusal names no model")
    if out["action"] == "deny" and "leave nothing open" in out["reason"]:
        if "open here: " not in out["reason"]:
            bad.append("refusal names no open model")
        if not call.cap and not call.session and not call.project and call.agent != "project" and claude_runs(
                None, found.definition, env.subagent_model, env.force, call.lists) == SESSION:
            bad.append("refused though the session's model would run it")
    if not everything and not env.force and out["action"] != "deny" and sent(out, found.tool_input) in found.closed:
        bad.append("A: a closed model is sent")
    within = [m for m in found.usable if not (call.session and not call.cap and stronger(m, call.session))]
    if "left as it is" in out["reason"] and within:
        bad.append("A: left as it is while a model is usable")
    named = runs_on(out)
    if named in ORDER and not everything:
        if call.cap and stronger(named, call.cap):
            bad.append("B: above max_tier")
        if call.session and not call.cap:
            owners = [call.session, call.run[0] if call.run else None, call.own_model if call.own else None]
            if call.agent in ("implementer", "architect", "user", "plugin") and found.definition["model"]:
                owners.append(found.definition["model"])
            if stronger(named, max((o for o in owners if o in ORDER), key=ORDER.index)):
                bad.append("B: above the session's model and the user's own choices")
    unknown = not call.cap and not call.session and not everything and out["action"] != "deny"
    # Each name in doubt is read both ways: what runs must hold the invariants under every reading.
    doubtful = [n for n in dict.fromkeys((found.definition.get("model"), env.subagent_model))
                if n and standing(n, call.lists) == "doubt"]
    for size in range(len(doubtful) + 1):
        for doubts in map(frozenset, itertools.combinations(doubtful, size)):
            bad += [kind for kind in read(call, found, env, out, asks, doubts, unknown) if kind not in bad]
    return bad


def read(call: Call, found: router.Facts, env: settings.Settings, out: dict, asks: bool | None, doubts: frozenset,
         unknown: bool) -> list:
    """The invariants `out` breaks when Claude Code blocks the names in doubt that `doubts` holds."""
    runs, bad = what_runs(out, found, env, call.lists, doubts), []
    if runs and runs[0] != SESSION and shut(runs[0], call.lists, doubts):
        bad.append("A: a closed model runs")
    project = call.project or call.agent == "project" and call.agent_model is not None
    bare = None
    if unknown and project:
        bare_facts, bare_reg, bare_env, _ = facts(call, call.lists, project=False, asks=asks)
        bare = router.decide(bare_facts, bare_reg, bare_env)
        would = what_runs(bare, bare_facts, bare_env, call.lists, doubts)
        if would is None:
            bad.append("C: runs where it is refused without the project's values")
        elif above(runs, would):
            bad.append("C: a project value raises the model" if runs[0] != would[0] else "C: a project value raises the effort")
    # A call left as sent that runs what it runs left as sent without the project's values runs as without the plugin.
    plain = out["action"] == "keep" and (bare is None or bare["action"] == "keep" and would == runs)
    if unknown and call.lists != OPEN and runs[0] != SESSION and not plain:
        open_facts, open_reg, open_env, _ = facts(call, OPEN)
        would = what_runs(router.decide(open_facts, open_reg, open_env), open_facts, open_env, OPEN)
        if would and above(runs, would, effort=False):
            bad.append("D: closed lists raise the model")
    return bad


class ClosedListInvariants(unittest.TestCase):
    def test_nothing_runs_a_closed_model_above_its_bound_or_above_what_it_runs_without_a_projects_values(self):
        counts, examples, cases = collections.Counter(), {}, 0
        for call in calls():
            cases += 1
            for kind in broken(call):
                counts[kind] += 1
                examples.setdefault(kind, call)
        self.assertGreaterEqual(cases, 25000)
        self.assertEqual(dict(counts), {}, "\n".join(f"{k}: {v}" for k, v in examples.items()))


def refusal(cap: str, closed: frozenset, session: str, named: str | None = None, effort: str | None = None) -> dict:
    """A general-purpose call under max_tier `cap` with `closed` the families the lists close."""
    tool_input = {"subagent_type": "general-purpose", "prompt": "x", "description": "x",
                  **({"model": named} if named else {}), **({"effort": effort} if effort else {})}
    usable = [m for m in REG.available(cap, table=health.Health()) if m not in closed]
    found = router.Facts(agent="general-purpose", tool_input=tool_input, usable=usable, closed=frozenset(closed),
                         definition={"source": "builtin", "name": "general-purpose", "model": None, "effort": None},
                         parent=session, session=session)
    return router.decide(found, REG, settings.Settings(cap=cap))


class CapRefusals(unittest.TestCase):
    def test_a_refusal_names_a_true_cause_and_ways_out_that_work(self):
        counts = collections.Counter()
        for cap, session, size in itertools.product(ORDER, ORDER, range(1, len(ORDER))):
            for opened in itertools.combinations(ORDER, size):
                closed = frozenset(ORDER) - set(opened)
                for named, effort in [(None, None), (None, "high"), *((m, None) for m in ORDER)]:
                    out = refusal(cap, closed, session, named, effort)
                    if out["action"] != "deny":
                        continue
                    text, where = out["reason"], (cap, opened, session, named, effort)
                    self.assertLessEqual(len(text), 600, where)
                    counts[f"max_tier is {cap}," in text] += 1
                    self.assertTrue(all(stronger(m, cap) for m in opened), where)
                    self.assertIn(f"leave open only models above it ({', '.join(opened)})", text, where)
                    self.assertNotEqual(refusal(opened[0], closed, session, named, effort)["action"], "deny", where)
                    self.assertNotEqual(refusal(cap, closed - {cap}, session, named, effort)["action"], "deny", where)
        self.assertEqual(dict(counts), {True: 264})
        out = refusal("haiku", frozenset({"haiku", "sonnet"}), "opus")
        self.assertIn("max_tier is haiku, and availableModels and deniedModels leave open only models above it (opus, fable)", out["reason"])


def staged(pin: str | None, project: bool, session: str | None, cap: str | None, named: str | None,
           closed: frozenset = frozenset(), own: str | None = None) -> dict:
    """A workflow stage under CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL `pin`, set by a project's settings or the person."""
    tool_input = {"subagent_type": "general-purpose", "prompt": "x", "description": "x", **({"model": named} if named else {})}
    found = router.Facts(agent="general-purpose", tool_input=tool_input,
                         usable=[m for m in REG.available(cap, table=health.Health()) if m not in closed], closed=closed,
                         definition={"source": "builtin", "name": "general-purpose", "model": None, "effort": None},
                         parent=session, session=session, bound=None if cap else session, workflow=True,
                         project_pins=frozenset({"CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL"} if project else ()))
    return router.decide(found, REG, settings.Settings(
        cap=cap, workflow_model=pin, own=(("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", own),) if own else ()))


class WorkflowPins(unittest.TestCase):
    def test_a_pin_wins_over_the_stages_own_model_so_one_above_the_bound_refuses_a_stage_that_names_a_model(self):
        counts = collections.Counter()
        for pin, project, (session, cap), named in itertools.product(
                ("haiku", "opus", "fable"), (True, False), (("opus", None), (None, "opus"), (None, None)),
                (None, "haiku", "sonnet", "fable")):
            out, where = staged(pin, project, session, cap, named), (pin, project, session, cap, named)
            bound = cap or session
            if bound:
                above = stronger(pin, bound) and (project or bool(cap))
            else:
                bare = staged(None, False, session, cap, named)
                above = project and (bare["action"] == "deny" or stronger(pin, bare["model"] or named or "haiku"))
            counts[(out["action"] == "deny", above, named is None)] += 1
            self.assertEqual(out["action"] == "deny", above, where)
            if above:
                self.assertIn("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", out["reason"], where)
                if bound:
                    self.assertEqual(out["reason"], staged(pin, project, session, cap, None)["reason"], where)
                else:
                    self.assertRegex(out["reason"], r"WORKFLOW_SUBAGENT_MODEL( \(\w+\))? in (\.claude/settings\.json|this folder)")
            elif named:
                self.assertEqual(staged(None, False, session, cap, named)["model"], out["model"], where)
        self.assertEqual(counts, {(True, True, False): 13, (True, True, True): 5, (False, False, False): 41, (False, False, True): 13})

    def test_a_pin_on_a_closed_model_leaves_a_stage_on_the_model_it_names(self):
        closed, unnamed = frozenset({"haiku", "opus"}), collections.Counter()
        for (session, cap), named in itertools.product(
                ((None, None), ("sonnet", None), ("fable", None), (None, "sonnet"), (None, "fable")),
                (None, "sonnet", "opus", "fable")):
            out, where = staged("haiku", False, session, cap, named, closed, own="haiku"), (session, cap, named)
            if named:
                bare = staged(None, False, session, cap, named, closed)
                self.assertEqual((out["action"], out["model"], out["effort"]), (bare["action"], bare["model"], bare["effort"]), where)
            else:
                self.assertIn("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL runs every workflow agent on haiku", out["reason"], where)
                unnamed[(out["action"], out["model"])] += 1
        # With the session's model known, the stage names it, where Claude Code runs it anyway.
        self.assertEqual(unnamed, {("rewrite", None): 1, ("rewrite", "sonnet"): 1, ("rewrite", "fable"): 1, ("deny", None): 2})
        self.assertEqual(staged("haiku", False, None, None, "opus", closed, own="haiku")["model"], "sonnet")
        mixed = staged("sonnet", True, None, None, "opus", closed, own="haiku")
        self.assertEqual((mixed["action"], mixed["model"]), ("rewrite", "sonnet"))

    def test_an_open_pin_above_the_bound_still_refuses_a_stage_that_names_a_model_under_closed_lists(self):
        out = staged("opus", False, None, "sonnet", "haiku", frozenset({"fable"}), own="opus")
        self.assertEqual(out["action"], "deny")
        self.assertIn("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", out["reason"])

    def test_a_refused_stage_under_a_projects_pin_offers_only_ways_out_a_stage_can_take(self):
        for own in (None, "haiku"):
            out = staged("fable", True, None, None, "haiku", own=own)
            self.assertEqual(out["action"], "deny", own)
            self.assertIn("Without it, ", out["reason"])
            self.assertNotIn("them", out["reason"])
            self.assertNotIn("Call it again", out["reason"])
            self.assertIn("set max_tier in /config or remove CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL.", out["reason"])
            self.assertNotEqual(staged(own, False, None, None, "haiku", own=own)["action"], "deny", own)
            self.assertNotEqual(staged("fable", True, None, "fable", "haiku", own=own)["action"], "deny", own)


if __name__ == "__main__":
    unittest.main()
