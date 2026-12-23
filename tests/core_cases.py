"""Routing decisions as JSON lines, one call and the Python router's answer each, for tests/mod/parity.ts to repeat through
the TypeScript core. `python3 tests/core_cases.py COUNT SEED` writes random calls; `record` wraps the router to write real ones."""
import json
import random
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins/model-router/scripts"))
from modelrouter import config, router  # noqa: E402
from modelrouter.config import EFFORTS, LEVELS  # noqa: E402
from modelrouter.registry import LevelSpec, Model, Rule  # noqa: E402
from modelrouter.settings import Settings  # noqa: E402

FACTS = {"agent": "agent", "tool_input": "toolInput", "usable": "usable", "closed": "closed", "blocked": "blocked",
         "doubtful": "doubtful", "listed": "listed", "parent": "parent", "near": "near", "on_record": "onRecord", "redoes": "redoes",
         "teammate": "teammate", "workflow": "workflow", "session_effort": "sessionEffort", "spawner_effort": "spawnerEffort",
         "turn_effort": "turnEffort", "effort_caps": "effortCaps", "effort_lock": "effortLock", "lagging": "lagging",
         "unsure": "unsure", "held_out": "heldOut", "managed": "managed", "policy_unread": "policyUnread",
         "project_pins": "projectPins", "bound": "bound", "session": "session", "asked": "asked", "sent_bare": "sentBare",
         "project_levels": "projectLevels", "runs": "runs", "moved_by": "movedBy", "project_moves": "projectMoves", "start": "start",
         "unread": "unread"}
SETTINGS = {"mode": "mode", "cap": "cap", "floor": "floor", "subagent_model": "subagentModel", "force": "force",
            "subagent_effort": "subagentEffort", "workflow_model": "workflowModel", "effort_level": "effortLevel", "own": "own",
            "provider": "provider"}
ANSWER = {"agent": "agent", "action": "action", "model": "model", "effort": "effort", "level": "level", "source": "source",
          "was": "was", "reason": "reason", "escalated_from": "escalatedFrom", "version": "version", "held": "held",
          "no_step": "noStep", "bound": "bound", "no_model": "noModel"}


def plain(value):
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return str(value) if isinstance(value, config.Level) else value


def pairs(value):
    return [[str(k), plain(v)] for k, v in value.items()]


def world(facts, reg, settings):
    out = {new: getattr(facts, old) for old, new in FACTS.items()}
    out = {k: pairs(v) if hasattr(v, "items") and k != "toolInput" else plain(v) for k, v in out.items()}
    d = facts.definition
    out["definition"] = d and {"modelUnread" if k == "model_unread" else k: plain(v) for k, v in d.items()}
    e = facts.earlier
    out["earlier"] = e and {"noEffort" if k == "no_effort" else k: plain(v) for k, v in e.items()}
    spec = lambda s: s and {"needs": s.needs, "effort": s.effort}  # noqa: E731
    levels = lambda table: [[str(k), spec(v)] for k, v in table.items()]  # noqa: E731
    return {"facts": out, "settings": {new: plain(getattr(settings, old)) for old, new in SETTINGS.items()}, "reg": {
        "models": [[n, {"name": n, "strength": m.strength, "cost": m.cost, "project": m.project, "twins": list(m.twins)}]
                   for n, m in reg.models.items()],
        "levels": levels(reg.levels), "trustedLevels": levels(reg.trusted_levels), "aliases": pairs(reg.aliases),
        "rules": [[n, {k: plain(getattr(r, k)) for k in ("model", "level", "route", "floor", "suggested")}] for n, r in reg.rules.items()],
        "unnamed": spec(reg.unnamed), "ownStandard": bool(reg.own_standard)}}


def answer(out):
    return out and {new: plain(out[old]) for old, new in ANSWER.items()}


def case(facts, reg, settings):
    given = world(facts, reg, settings)
    return {**given, "want": answer(router.decide(facts, reg, settings)), "fork": answer(router.fork_held(facts, reg, settings)),
            "needs": router.needs_model(facts, settings, reg)}


def draw(rng, base):
    """One random call. Most fields keep their defaults, so each case crosses a few features and not all of them."""
    some = lambda p, make, other=None: make() if rng.random() < p else other  # noqa: E731
    one = rng.choice
    names = ["haiku", "sonnet", "opus", "fable"]
    ids = names * 3 + ["claude-opus-5-6", "claude-sonnet-5-6[1m]", "claude-haiku-5-5", "claude-fable-5-2", "best", "opusplan", "default",
                       "gpt-5", "Opus", " opus ", "us.anthropic.claude-opus-5-6-v1", "titan", "bad name!"]
    effort = lambda: one(EFFORTS)  # noqa: E731
    of = lambda pool, most: frozenset(rng.sample(pool, rng.randint(1, most)))  # noqa: E731
    agent = one(["general-purpose", "general-purpose", "worker", "worker", "Explore", "Plan", "fork", "code-reviewer", "web-fetch",
                 "model-router:implementer", "model-router:reviewer", "model-router:architect"])
    builtin = agent in ("general-purpose", "Explore", "Plan", "fork")
    source = "builtin" if builtin and rng.random() < .8 else "plugin" if agent.startswith("model-router:") and rng.random() < .8 else \
        one(["user", "project", "project", "plugin"])
    d = {"source": source, "name": agent, "model": None, "inherits": False, "effort": None, "tools": None, "disallowed": None}
    if source != "builtin":
        d["model"] = some(.55, lambda: one(ids))
        d["inherits"] = not d["model"] and rng.random() < .3
        d["effort"] = some(.3, effort)
        d["tools"] = some(.4, lambda: one([["Read"], ["Read", "Edit"], ["Bash(git:*)"], ["*"], []]))
        d["disallowed"] = some(.15, lambda: one([["Edit", "Write"], ["Edit", "Write", "NotebookEdit", "Bash", "PowerShell", "Monitor"]]))
        d.update(some(.08, lambda: {"memory": "project"}, {}))
        d.update(some(.08, lambda: one([{"unread": True}, {"model_unread": True}]), {}))
    definition = None if rng.random() < .05 else {"name": agent, "source": one(["workflow", "teammate"]), "model": None} if rng.random() < .03 else d
    call = {"prompt": "x", "description": one(["Fix the bug", "Review the diff", "Security review", "Design the API", "Fix review notes"])}
    call.update(some(.45, lambda: {"model": one(ids)}, {}))
    call.update(some(.15, lambda: {"effort": effort()}, {}))

    reg = base
    if rng.random() < .1:
        reg = replace(reg, models={**reg.models, "titan": Model("titan", one([2.5, 3, 5]), one([None, 1]), project=rng.random() < .7,
                                                                twins=("gpt-5",) if rng.random() < .3 else ())})
    spec = lambda: LevelSpec(one([1, 2, 3, 4]), effort())  # noqa: E731
    if rng.random() < .1:
        reg = replace(reg, levels={**reg.levels, one(LEVELS): spec()})
    if rng.random() < .08:
        level = one(LEVELS)
        mine = spec()
        reg = replace(reg, levels={**reg.levels, level: mine}, trusted_levels={**reg.trusted_levels, level: mine},
                      own_standard=level == LEVELS[1])
    if rng.random() < .1:
        reg = replace(reg, unnamed=LevelSpec(one([1, 2, 3]), effort()))
    if rng.random() < .25:
        rule = one([Rule(model=one(ids)), Rule(level=one(LEVELS)), Rule(route=False), Rule(floor=one(LEVELS)), Rule(suggested=one(ids)),
                    Rule(floor=one(LEVELS), suggested=one(ids)), Rule(model=one(ids), floor=one(LEVELS))])
        reg = replace(reg, rules={**reg.rules, agent: rule})

    cap = some(.2, lambda: one(names))
    floor = some(.15, lambda: one(names[1:]))
    floor = None if floor and cap and reg.stronger(floor, cap) else floor
    closed = some(.27, lambda: of(names, one([2, 3, 4])), frozenset())
    runs = some(.1, lambda: {k: one([n for n in names if n != k]) for k in of([*names, "claude-opus-5-6"], 2)}, {})
    where = lambda n: runs.get(n, n)  # noqa: E731
    usable = [n for n in reg.by_strength() if n not in closed and not (cap and reg.stronger(where(n), cap))
              and not (floor and reg.stronger(floor, where(n)))]
    session = some(.6, lambda: one(["opus", "opus", "opus", "sonnet", "fable", "haiku"]))
    bound = session if session and not cap and rng.random() < .85 else None
    pins = ["CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL",
            "CLAUDE_CODE_SUBAGENT_EFFORT", "CLAUDE_CODE_EFFORT_LEVEL"]
    settings = Settings(mode=one(["auto"] * 19 + ["off"]), cap=cap, floor=floor,
                        subagent_model=some(.2, lambda: one([*ids, "inherit"])), force=rng.random() < .07,
                        workflow_model=some(.15, lambda: one(ids)), subagent_effort=some(.12, lambda: one([*EFFORTS, "auto"])),
                        effort_level=some(.08, lambda: one([*EFFORTS, "auto"])),
                        own=some(.1, lambda: tuple((p, one(names) if p.endswith("MODEL") else "1" if p.endswith("FORCE") else effort())
                                                   for p in sorted(of(pins, 2))), ()),
                        provider=one([None] * 6 + ["bedrock", "unknown"]))
    values = {pins[0]: settings.subagent_model, pins[1]: settings.force, pins[2]: settings.workflow_model,
              pins[3]: settings.subagent_effort, pins[4]: settings.effort_level}
    earlier = some(.2, lambda: {"level": one([*map(str, LEVELS), None]), "model": one(names), "effort": one([*EFFORTS, None]),
                                **some(.1, lambda: {"no_effort": True}, {}), **some(.1, lambda: {"inherited": True}, {})})
    parent = one([session, session, session, None, *names]) if session else some(.3, lambda: one(names))
    return router.Facts(
        agent=agent, tool_input=call, usable=usable, definition=definition, closed=closed,
        blocked=some(.1, lambda: frozenset({"gpt-5"}), frozenset()), doubtful=some(.06, lambda: of(["gpt-5", "bad name!"], 2), frozenset()),
        listed=some(.1, lambda: of(names, 2), frozenset()), parent=parent, near=some(.6, lambda: parent, session), earlier=earlier,
        on_record=rng.random() < .7, redoes=some(.05, lambda: one(LEVELS)) if not earlier else None, teammate=rng.random() < .1,
        workflow=rng.random() < .15, session_effort=some(.3, effort), spawner_effort=some(.08, effort), turn_effort=some(.06, effort),
        effort_caps=some(.1, lambda: {n: effort() for n in of(names, 3)}, {}), effort_lock=some(.04, effort),
        lagging=some(.08, lambda: of(names, 2), frozenset()), unsure=some(.08, lambda: of(names, 2), frozenset()),
        held_out=some(.2, lambda: frozenset(n for n in closed if rng.random() < .5), frozenset()),
        managed=some(.08, lambda: of(pins, 3), frozenset()), policy_unread=rng.random() < .05,
        project_pins=frozenset(p for p, v in values.items() if v and rng.random() < .5), bound=bound, session=session,
        asked=some(.12, lambda: one(names)), project_levels=some(.1, lambda: {n: (effort(), some(.5, effort)) for n in of(names, 3)}, {}),
        runs=runs, moved_by={k: f"ANTHROPIC_DEFAULT_{k.upper()}_MODEL" for k in runs},
        project_moves=frozenset(k for k in runs if rng.random() < .5), start=some(.3, lambda: "/repo"),
        unread=some(.03, lambda: one([(".claude/settings.json",), (".claude/settings.json (sets ANTHROPIC_MODEL)",),
                                          (".claude/settings.json", ".claude/settings.local.json (sets ANTHROPIC_MODEL)")]), ())), reg, settings


def main(count, seed):
    rng, base, failed = random.Random(seed), config.load(), 0
    for _ in range(count):
        try:
            print(json.dumps(case(*draw(rng, base))))
        except Exception as error:  # a call no reader could gather
            failed += 1
            print(f"{type(error).__name__}: {error}", file=sys.stderr) if failed < 4 else None
    print(f"{count - failed} cases, {failed} the Python router raised on", file=sys.stderr)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
