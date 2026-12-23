"""Routing decisions as JSON lines, one call and the Python router's answer each, for tests/mod/parity.ts to repeat through
the TypeScript core. `python3 tests/core_cases.py COUNT SEED` writes random calls, and with `configs` after them random override files."""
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
    return {"facts": out, "settings": {new: plain(getattr(settings, old)) for old, new in SETTINGS.items()}, "reg": registry(reg)}


def registry(reg):
    spec = lambda s: s and {"needs": s.needs, "effort": s.effort}  # noqa: E731
    levels = lambda table: [[str(k), spec(v)] for k, v in table.items()]  # noqa: E731
    return {
        "models": [[n, {"name": n, "strength": m.strength, "cost": m.cost, "project": m.project, "twins": list(m.twins)}]
                   for n, m in reg.models.items()],
        "levels": levels(reg.levels), "trustedLevels": levels(reg.trusted_levels), "aliases": pairs(reg.aliases),
        "rules": [[n, {k: plain(getattr(r, k)) for k in ("model", "level", "route", "floor", "suggested")}] for n, r in reg.rules.items()],
        "unnamed": spec(reg.unnamed), "ownStandard": bool(reg.own_standard)}


def answer(out):
    return out and {new: plain(out[old]) for old, new in ANSWER.items()}


def case(facts, reg, settings):
    given = world(facts, reg, settings)
    return {**given, "want": answer(router.decide(facts, reg, settings)), "fork": answer(router.fork_held(facts, reg, settings)),
            "needs": router.needs_model(facts, settings, reg)}


def files(rng):
    """A user's and a project's override file, with well-formed, wrong and hostile values."""
    one = rng.choice
    names = ["haiku", "Sonnet", "opus", "fable", "titan", "son", "my opus x", "gpt-5", "__proto__", "constructor", "bad name!", ""]
    number = lambda: one([0, 1, 1.5, 2, 2.5, 3, 4, 5, 12.25, -1, True, "2", None, 1e400])  # noqa: E731
    effort = lambda: one([*EFFORTS, *EFFORTS, None, "turbo", 3, ["high"]])  # noqa: E731
    some = lambda fields: {k: make() for k, make in fields.items() if rng.random() < .6}  # noqa: E731
    odd = lambda good: good() if rng.random() < .93 else one([None, [], "x", 5, True, {}])  # noqa: E731
    model = lambda: odd(lambda: some({"strength": number, "cost": number}))  # noqa: E731
    level = lambda: odd(lambda: some({"needs": number, "effort": effort}))  # noqa: E731
    rule = lambda: odd(lambda: some({"model": lambda: one(["opus", "claude-opus-5-6", "gpt-5", "bad name!", "", None, 5]),  # noqa: E731
                                     "level": lambda: one([*map(str, LEVELS), "x", None, 2]), "route": lambda: one([True, False, None, "no"])}))
    table = lambda keys, make: lambda: odd(lambda: {k: make() for k in rng.sample(keys, rng.randint(0, 3))})  # noqa: E731
    sections = {"models": table(names, model), "levels": table([*map(str, LEVELS), "Standard", "__proto__"], level),
                "agents": table(["worker", "model-router:implementer", "Explore", "bad name!", "constructor"], rule)}
    extra = {"unnamed": level, "routing_mode": lambda: "off", "schema": lambda: one([1, 2, "2", True])}
    out = [{k: make() for k, make in {**sections, **extra}.items() if rng.random() < .45} for _ in range(2)]
    return [f if rng.random() < .97 else one([[], None, 3]) for f in out]


def built(base, user, project):
    """What `config.build` makes of the files, as core/config.ts reports it."""
    reg = config.build(base, user, project)
    return {"reg": registry(reg), "problems": list(reg.problems), "held": [[h.kind, h.name, h.reason] for h in reg.held],
            "newer": [config._newer(f) if isinstance(f, dict) else False for f in (user, project)],
            "newest": pairs(reg.newest), "olderAliases": [[k, pairs(v)] for k, v in reg.older_aliases.items()],
            "laterAliases": pairs(reg.later_aliases), "laterFrom": list(reg.later_from), "blockedAliases": pairs(reg.blocked_aliases),
            "session": pairs(reg.session)}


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


def damaged(rng, shipped):
    """The shipped table with a few entries wrong. Left out, as only the TypeScript handles them well: an empty twin name or
    twins that are no list, and an older alias that is no text."""
    base = json.loads(json.dumps(shipped))
    for _ in range(rng.randint(1, 3)):
        name = rng.choice(["haiku", "sonnet", "opus", "fable"])
        rng.choice([lambda: base["models"].pop(name, None), lambda: base["models"].update({name: {"cost": 1}}),
                    lambda: base["models"].update({name: {"strength": 4, "twins": rng.choice([[5, "Twin"], ["twin"]])}}),
                    lambda: base["levels"].pop(rng.choice([str(level) for level in LEVELS]), None),
                    lambda: base["levels"].update(standard={"needs": "2", "effort": "turbo"}),
                    lambda: base["aliases"].update(best=rng.choice([5, "missing", "haiku"])),
                    lambda: base.update(blocked_aliases={name: rng.choice(["x", ["a", 5]]), "missing": ["a"]}),
                    lambda: base.update(older_aliases={"$note": {"opus": "x"}, "bedrock": rng.choice([5, {"opus": "a"}])}),
                    lambda: base.update(agents={"worker": rng.choice([5, {"level": "complex", "route": False}])}),
                    lambda: base.update(models=rng.choice([None, []]))])()
        if not isinstance(base["models"], dict):
            break
    return base


def configs(count, seed):
    """The shipped table first, then COUNT pairs of override files, each with the registry the Python builds from it."""
    rng, shipped = random.Random(seed), config.base_config()
    base = shipped
    yield {"base": base}
    for n in range(count):
        if n % 20 == 19:  # a damaged shipped file now and then, which must build the same too
            base = damaged(rng, shipped) if base is shipped else shipped
            yield {"base": base}
        user, project = files(rng)
        yield {"user": user, "project": project, "built": built(base, user, project)}


def main(count, seed, kind="calls"):
    if kind == "configs":
        for line in configs(count, seed):
            print(json.dumps(line))
        return
    rng, base, failed = random.Random(seed), config.load(), 0
    for _ in range(count):
        try:
            print(json.dumps(case(*draw(rng, base))))
        except Exception as error:  # a call no reader could gather
            failed += 1
            print(f"{type(error).__name__}: {error}", file=sys.stderr) if failed < 4 else None
    print(f"{count - failed} cases, {failed} the Python router raised on", file=sys.stderr)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
