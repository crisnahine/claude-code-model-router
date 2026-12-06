"""What runs when availableModels and deniedModels close models, held over a seeded sample of calls: sessions, max_tier,
every set of closed models, the model a call names, agents from every source, a project's settings, the user's own
values, first runs and redos. What runs is what Claude Code runs for the answer (`router.claude_code_runs`), with the
mod's reading of it: a model the answer names, else the caller's, unless the answer takes it off the call.

(A) The router never sends a model the lists close, and a caller's model never stays on a call the router sends to the
session's model; so a closed model runs only as Claude Code's fallback to the session's model on a call sent with none.
(B) Nothing the router names is above the bound: max_tier, else the session's model, which the user's own choices (their
rule, an agent file of theirs or a plugin's, their CLAUDE_CODE_SUBAGENT_MODEL) and a redo's run raise to their own model.
(C) With no bound known, what runs with a project's values is never a stronger named model than what runs with every
project value removed, nor any other effort on the same model, unset included, and a call runs on the session's model in
place of a named one only when the lists leave nothing usable at or under the choice.
(D) With no bound known, closing models never makes a stronger named model run than with the lists open."""
from __future__ import annotations

import collections
import dataclasses
import itertools
import random
import re
import unittest

from support import Level, Rule, cfg, health, ladder, router, settings

REG = cfg.shipped()
ORDER = ["haiku", "sonnet", "opus", "fable"]
EFFORTS = list(cfg.EFFORTS)
VAR, FORCE = "CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE"


def definition(kind: str, model: str | None) -> dict:
    if kind == "builtin":
        return {"source": "builtin", "name": "general-purpose", "model": None, "effort": None}
    if kind == "implementer":
        return {"source": "plugin", "name": "model-router:implementer", "model": "sonnet", "effort": None, "inherits": False}
    if kind == "architect":
        return {"source": "plugin", "name": "model-router:architect", "model": "opus", "effort": "high", "inherits": False,
                "tools": ["Read", "Grep", "Glob"]}
    return {"source": kind, "name": f"{kind}-agent", "model": model, "inherits": False, "effort": None, "tools": None,
            "disallowed": None}


@dataclasses.dataclass(frozen=True)
class Call:
    session: str | None
    cap: str | None
    closed: tuple
    named: str | None  # the model the call names
    agent: str  # builtin, implementer, architect, or the source of an agent file: user, plugin or project
    agent_model: str | None  # what that agent file names
    project: str | None  # rule (a model), level, var or force: what a project's settings set
    project_model: str
    own: str | None  # rule or var: what the user's own settings set
    own_model: str
    run: tuple | None  # the model and effort of the run a redo redoes


def facts(call: Call, closed: tuple, project: bool = True, asks: bool | None = None) -> tuple:
    """The facts, registry and settings for `call`; without `project`, every value a project controls left out. A redo
    of a call that asks for more than the run it redoes runs as named, as `spawn.facts` decides from the call itself."""
    agent = definition(call.agent, call.agent_model)
    if not project and call.agent == "project":
        agent["model"] = None
    rule = Rule(model=call.own_model if call.own == "rule" else None,
                suggested=call.project_model if project and call.project == "rule" else None,
                floor=Level.complex if project and call.project == "level" else None)
    reg = dataclasses.replace(REG, rules={agent["name"]: rule}) if rule != Rule() else REG
    pinned = project and call.project in ("var", "force")
    value = call.project_model if pinned else call.own_model if call.own == "var" else None
    env = settings.Settings(cap=call.cap, subagent_model=value, force=pinned and call.project == "force")
    pins = frozenset({VAR, *([FORCE] if call.project == "force" else [])}) if pinned else frozenset()
    usable = [m for m in REG.available(call.cap, table=health.Health()) if m not in closed]
    tool_input = {"subagent_type": agent["name"], "prompt": "x", "description": "Redo: x" if call.run else "x",
                  **({"model": call.named} if call.named else {})}
    found = router.Facts(agent=agent["name"], tool_input=tool_input, usable=usable, closed=frozenset(closed),
                         definition=agent, parent=call.session, bound=None if call.cap else call.session,
                         session=call.session, project_pins=pins)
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
    """Every session, max_tier, set of closed models, named model and run; the rest drawn, ten draws where no bound is
    known, where a project's values and closed lists could raise a call. Then, with no bound known, every agent file and
    variable over every closed set and named model, where a project's file or variable runs in place of a call's model."""
    rng = random.Random(seed)
    sets = [s for size in range(len(ORDER) + 1) for s in itertools.combinations(ORDER, size)]
    runs = [None] + [(m, e) for m in ORDER for e in ("low", "medium", "high")]
    for session, cap, closed, named, run in itertools.product([None, *ORDER], [None, *ORDER], sets, [None, *ORDER], runs):
        for _ in range(1 if session or cap else 10):
            agent = rng.choice(["builtin", "implementer", "architect", "user", "project"])
            project = rng.choice([None, "rule", "level", "var", "force"])
            own = rng.choice([None, "rule", "var"])
            if project in ("var", "force") and own == "var":
                own = None
            yield Call(session, cap, closed, named, agent, rng.choice(ORDER), project, rng.choice(ORDER), own,
                       rng.choice(ORDER), run)
    for agent, model, closed, named, var in itertools.product(
            ["project", "user", "plugin"], [None, *ORDER], [s for s in sets if 0 < len(s) < len(ORDER)], [None, *ORDER],
            [None, ("var", "haiku"), ("var", "opus"), ("own", "haiku"), ("own", "opus")]):
        project, own = (var[1], None) if var and var[0] == "var" else (None, var[1] if var else None)
        yield Call(None, None, closed, named, agent, model, "var" if project else None, project or "haiku",
                   "var" if own else None, own or "haiku", None)


def runs_on(decision: dict) -> str | None:
    return None if decision["action"] == "deny" else decision["model"] or decision["was"]


def stronger(a: str, b: str) -> bool:
    return ORDER.index(a) > ORDER.index(b)


def sent(decision: dict, tool_input: dict) -> str | None:
    """The model the call carries to Claude Code: the answer's, else the caller's unless the answer takes it off."""
    if decision["action"] == "rewrite" and decision["model"]:
        return decision["model"]
    if router.drops_model(decision, tool_input):
        return None
    return tool_input.get("model")


def what_runs(decision: dict, found: router.Facts, env: settings.Settings, closed: tuple) -> str | None:
    """What Claude Code runs for the answer: a registry model, router.SESSION, or None when the spawn is refused."""
    if decision["action"] == "deny":
        return None
    return router.claude_code_runs(REG, sent(decision, found.tool_input), found.definition, env.subagent_model,
                                   env.force, frozenset(closed))


def broken(call: Call) -> list:
    """The invariants `call` breaks."""
    found, reg, env, asks = facts(call, call.closed)
    out = router.decide(found, reg, env)
    runs, bad = what_runs(out, found, env, call.closed), []
    everything = set(call.closed) >= set(ORDER)  # the one state the router steps aside in
    if out["action"] == "deny" and not any(m in out["reason"] for m in ORDER):
        bad.append("refusal names no model")
    if out["action"] == "deny" and "leave nothing open" in out["reason"]:
        if "open here: " not in out["reason"]:
            bad.append("refusal names no open model")
        if not call.cap and not call.session and not call.project and call.agent != "project" and router.claude_code_runs(
                REG, None, found.definition, env.subagent_model, env.force, frozenset(call.closed)) == router.SESSION:
            bad.append("refused though the session's model would run it")
    if not everything and not env.force and out["action"] != "deny":
        if sent(out, found.tool_input) in call.closed:
            bad.append("A: a closed model is sent")
        if router.sends_none(out) and call.named and sent(out, found.tool_input) is not None:
            bad.append("A: a caller's model stays on a call sent to the session's model")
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
            if stronger(named, max((o for o in owners if o), key=ORDER.index)):
                bad.append("B: above the session's model and the user's own choices")
    unknown = not call.cap and not call.session and not everything and out["action"] != "deny"
    if unknown and (call.project or call.agent == "project"):
        bare_facts, bare_reg, bare_env, _ = facts(call, call.closed, project=False, asks=asks)
        bare = router.decide(bare_facts, bare_reg, bare_env)
        would = what_runs(bare, bare_facts, bare_env, call.closed)
        bad += [f"C: a project value {k}" for k in raised(runs, out, would, bare, found.usable)]
        if bare["action"] != "deny" and runs == would and out["effort"] != bare["effort"]:
            bad.append("C: a project value changes the effort on the same model")
    if unknown and call.closed:
        open_facts, open_reg, open_env, _ = facts(call, ())
        opened = router.decide(open_facts, open_reg, open_env)
        would = what_runs(opened, open_facts, open_env, ())
        bad += [f"D: closed lists {k}" for k in raised(runs, out, would, opened, found.usable, named_only=True)
                if "effort" not in k]
    return bad


def on_session(decision: dict, usable: list) -> bool:
    """The call goes with no model because the lists leave nothing usable at or under the model it would name."""
    found = re.search(r"close (\w+) and leave nothing open at or under it, so this runs on the session's model",
                      decision["reason"])
    return bool(found) and not any(not stronger(m, found[1]) for m in usable)


def raised(runs: str | None, out: dict, would: str | None, than: dict, usable: list, named_only: bool = False) -> list:
    """How what runs for `out` is above what runs for `than`: a stronger model, a model where `than` runs on the
    session's (above the weakest usable, or any where the lists leave nothing usable under `than`'s choice), the session's
    where `than` runs a named model and the lists leave something
    usable under `out`'s choice, or more effort on the same model, set where `than` leaves it unset. With `named_only`,
    the session's model is never above a named one."""
    if would is None or runs is None:
        return []
    if would == router.SESSION:
        if runs == would:
            return []
        if on_session(than, usable):  # every usable model is above the one `than` would name
            return ["runs a model above the choice"]
        return ["sets a model"] if usable and stronger(runs, min(usable, key=ORDER.index)) else []
    if runs == router.SESSION:
        return [] if named_only or on_session(out, usable) else ["runs on the session's model"]
    if stronger(runs, would):
        return ["raises the model"]
    if runs == would and out["effort"] and (than["effort"] is None or EFFORTS.index(out["effort"]) > EFFORTS.index(than["effort"])):
        return ["raises the effort"]
    return []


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


if __name__ == "__main__":
    unittest.main()
