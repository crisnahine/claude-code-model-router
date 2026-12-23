"""Routing decisions as JSON lines, one call and the Python router's answer each, for tests/mod/parity.ts to repeat through
the TypeScript core. `python3 tests/core_cases.py COUNT SEED` writes random calls, and with `configs` after them random override files, or with
`setups` random settings sources, variables, options and a call, with `health` rows of results, or
with `prompts` random prompts."""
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


def renamed(table):
    return table and {{"model_unread": "modelUnread", "no_effort": "noEffort"}.get(k, k): plain(v) for k, v in table.items()}


def told(facts):
    out = {new: getattr(facts, old) for old, new in FACTS.items()}
    out = {k: pairs(v) if hasattr(v, "items") and k != "toolInput" else plain(v) for k, v in out.items()}
    return {**out, "definition": renamed(facts.definition), "earlier": renamed(facts.earlier)}


def world(facts, reg, settings):
    return {"facts": told(facts), "settings": {new: plain(getattr(settings, old)) for old, new in SETTINGS.items()}, "reg": registry(reg)}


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
    return {"kind": "call", **world(facts, reg, settings), "want": {
        **answer(router.decide(facts, reg, settings)), "fork": answer(router.fork_held(facts, reg, settings)),
        "needs": router.needs_model(facts, settings, reg)}}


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
    yield {"kind": "base", "base": base}
    for n in range(count):
        if n % 20 == 19:  # a damaged shipped file now and then, which must build the same too
            base = damaged(rng, shipped) if base is shipped else shipped
            yield {"kind": "base", "base": base}
        user, project = files(rng)
        yield {"kind": "config", "user": user, "project": project, "want": built(base, user, project)}


IDS = ["claude-opus-5-6", "claude-opus-5-5", "claude-opus-4-6", "claude-opus-4-5-20251101", "claude-sonnet-5-6", "claude-sonnet-5-5",
       "claude-sonnet-4-6", "claude-sonnet-4-5", "claude-sonnet-4-5-20250929", "claude-haiku-5-5", "claude-haiku-4-5", "claude-haiku-4-5-20251001",
       "claude-fable-5-2", "claude-fable-5", "claude-mythos-5-2", "claude-opus-5-6[1m]", "claude-sonnet-4-20250514", "claude-3-5-haiku-20241022"]
OWN_IDS = ["us.anthropic.claude-opus-5-6", "eu.anthropic.claude-sonnet-5-5", "us.anthropic.claude-sonnet-4-5-20250929-v1:0", "anthropic.claude-opus-5",
           "anthropic.claude-sonnet-5", "claude-opus-4-5@20251101", "arn:aws:bedrock:eu-west-1:123456789012:inference-profile/eu.anthropic.claude-opus-5-5",
           "us.anthropic.claude-haiku-5-5", "global.anthropic.claude-sonnet-5-6"]
UNPLACED = ["gpt-5", "gpt-5-20260101", "gpt-5-mini", "vendor/gpt-5", "GPT-5", "gpt", "my-deployment-20260101", "inherit"]
OTHERS = ["gpt-5", "my-deployment", "team-opus-prod", "best", "opusplan", "default", "Opus", " sonnet ", "mythos", "claude-", "opus-5", ""]


def sources(rng):
    """The settings of each source, as Claude Code hands them to a mod."""
    one, chance = rng.choice, lambda p: rng.random() < p
    names = ["haiku", "sonnet", "opus", "fable"]
    entry = lambda: one([*names, *names, *IDS, *OWN_IDS, *OTHERS]) if chance(.98) else one([5, None, "x" * 200, "x" * 201])  # noqa: E731
    entries = lambda most: [entry() for _ in range(rng.randint(0, most))]  # noqa: E731
    level = lambda: one([*EFFORTS, "turbo", 3])  # noqa: E731

    targets = [*OWN_IDS[:3], "my-deployment", "team-opus-prod"]

    def layer(source):
        out = {}
        if chance(.06):  # names of the user's own, listed: Claude Code opens the models they stand for
            family = one(["claude-opus-", "claude-sonnet-"])
            return {"modelOverrides": {i: one(targets) for i in IDS[:8] if i.startswith(family) and chance(.7)}, "availableModels": [*targets, entry()]}
        if chance(.22):
            out["availableModels"] = entries(5) if chance(.96) else one(["opus", None, [*["x"] * 199, "opus"], [*["x"] * 200, "opus"]])
        if chance(.3 if source == "policy" else .05):
            out["deniedModels"] = entries(3) if chance(.95) else one(["opus", ["opus"] * 200, ["opus"] * 201])
        if chance(.1):
            out["availableModelsMatch"] = one(["exact", "exact", "prefix"])
        if chance(.15):
            out["modelOverrides"] = {one(IDS): one([*IDS, *OWN_IDS, "my-deployment", "gpt-5", " x "]) for _ in range(rng.randint(1, 3))} \
                if chance(.93) else one([True, False, {}, {"claude-opus-5-6": 5}])
        for key in ("maxEffortLevel", "effortLevel", "lockedEffortLevel"):
            if chance(.1):
                out[key] = level()
        if chance(.12):
            out["modelSettings"] = {one([*names, *IDS, "gpt-5"]): one([{"maxEffortLevel": level()}, {"effortLevel": level()},
                                                                     {"effortLevel": level(), "maxEffortLevel": level()}, 5]) for _ in range(2)}
        return out if chance(.99) else one([None, 5])
    return {s: layer(s) for s in ("policy", "user", "project", "local", "flag")}


def setups(count, seed):
    """COUNT random setups, each with what `settings.Snapshot` and its lists make of it."""
    import os
    from types import SimpleNamespace
    from unittest import mock
    from modelrouter import agents, allowlist, calls, launch, settings
    rng, base = random.Random(seed), config.base_config()
    one, chance = rng.choice, lambda p: rng.random() < p
    providers = ["BEDROCK", "VERTEX", "FOUNDRY", "ANTHROPIC_AWS", "ANTHROPIC_GOOGLE_CLOUD", "MANTLE"]
    yield {"kind": "base", "base": base}
    for _ in range(count):
        user, project = files(rng) if chance(.25) else (None, None)
        for models in (f["models"] for f in (user, project) if isinstance(f, dict) and isinstance(f.get("models"), dict)):
            models.pop("", None)  # every ID holds an empty name, so the Python places any unknown model there: not worth copying
        reg = config.build(base, user, project)
        drawn = draw(rng, reg)[0]
        if chance(.2):  # a rule for this very agent, from the person's file or the project's
            rule = {"agents": {drawn.agent: one([{"model": one(IDS)}, {"model": one(IDS)}, {"level": one(LEVELS).value}])}}
            user, project = one([(rule, None), (None, rule)])
            reg = config.build(base, user, project)
        names = list(reg.models)
        raw = sources(rng) if chance(.8) else {}
        on = {f"CLAUDE_CODE_USE_{p}": one(["1", "true"]) for p in (rng.sample(providers, one([1, 1, 1, 2])) if chance(.6) else [])}
        gateway = not on and chance(.1)
        alias = lambda n: f"ANTHROPIC_DEFAULT_{n.upper()}_MODEL"  # noqa: E731
        pins = {n: one([*IDS, *OWN_IDS, "my-deployment", *names]) for n in (rng.sample(names, one([1, 1, 2])) if chance(.3) else [])}
        replaced = {n for n in pins if chance(.4)}
        shell = {n: one(IDS) for n in replaced if chance(.4)}
        region = {k: v for k, v in (("ANTHROPIC_BEDROCK_REGION_PREFIX", one(["", "eu", "us", "global", "x"])),
                                    ("AWS_REGION", one(["", "us-east-1", "eu-west-1", "ap-south-1", "nowhere"])),
                                    ("AWS_DEFAULT_REGION", one(["", "eu-west-1"]))) if v and chance(.5)}
        agent = {k: v for k, v in (("CLAUDE_CODE_SUBAGENT_MODEL", one([*names, *UNPLACED])), ("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", one(["1", "0"])),
                                   ("CLAUDE_CODE_SUBAGENT_EFFORT", "low"), ("CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL", one(["opus", *UNPLACED])),
                                   ("CLAUDE_CODE_EFFORT_LEVEL", "high"), ("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS", "1")) if chance(.1)}
        doubt = chance(.1)  # nothing tells yet which version an alias runs, where a call that names one keeps the alias
        if doubt:
            on, gateway, pins, raw, region = {"CLAUDE_CODE_USE_BEDROCK": "1"}, False, {}, {}, {"AWS_REGION": "eu-west-1"}
        env = {**on, **{alias(n): v for n, v in pins.items()}, **region, **agent}
        options = {k: v for k, v in (("max_tier", one([*names, "none", " Opus "])), ("min_tier", one([*names, "none"])), ("routing_mode", one(["off", "auto", "x"])),
                                     ("delegation", one(["on", "off", "strict", "x"])), ("verify_gate", one(["false", "true", "no"])),
                                     ("session_check", one(["off", "ask"])), ("session_family", one(names))) if chance(.3)}
        parent = one([None, *IDS, *OWN_IDS, "gpt-5", "my-deployment", "opus"]) if chance(.8) else None
        nested, session = chance(.3), one([None, *IDS, "gpt-5"])
        claude = one([(), (2, 1, 353), (2, 1, 354), (2, 1, 357), (2, 1, 357)])
        down, older = [n for n in [*names, *IDS[:12]] if chance(.03)], {n: chance(.5) for n in names if chance(.12)}
        behind, declared = [n for n in names if chance(.1)], {"my-deployment": one(names)} if chance(.4) else {}
        if doubt:
            claude, parent, nested, down, older = one([(), claude]), None, False, [], {}
            session = one([None, None, session])
            drawn = replace(drawn, agent="model-router:implementer", definition={**(drawn.definition or {}), "source": "plugin"}) if chance(.6) else drawn
        profile, switched = one(["", "eu-west-1", "us-east-1"]), one([None, None, None, "off", "auto"])
        ask = {"ids": rng.sample([*IDS, *OWN_IDS], 5), "given": one([None, *OWN_IDS, *IDS, "my-deployment", "team-opus-prod"]), "later": chance(.5),
               "cap": one([None, *names]), "floor": one([None, None, *names]), "learn": [one(names), one([*IDS, *OWN_IDS])], "wanted": one(names),
               "flag": one([None, None, *EFFORTS]), "locked": chance(.2), "models": rng.sample([*names, *IDS, *OWN_IDS, "gpt-5"], 3)}
        call = {"agent": drawn.agent, "toolInput": dict(drawn.tool_input), "definition": renamed(drawn.definition),
                "kind": one(["subagent"] * 8 + ["workflow", "teammate"]), "sessionEffort": drawn.session_effort,
                "spawnerEffort": rng.choice(EFFORTS) if nested and chance(.3) else None, "turnEffort": drawn.turn_effort, "managed": plain(drawn.managed), "policyUnread": drawn.policy_unread,
                "projectPins": plain(drawn.project_pins - drawn.managed), "asked": drawn.asked, "last": renamed(drawn.earlier) if chance(.7) else None,
                "start": drawn.start, "unread": plain(drawn.unread)}
        if chance(.25):
            call["toolInput"]["description"] = one(["Redo: ", "redo:redo: ", " REDO:"]) + call["toolInput"]["description"]
        # A value the provider's own variables hold is passed through os.environ, which Snapshot reads.
        with mock.patch.dict(os.environ, {**env, **{f"CLAUDE_PLUGIN_OPTION_{k.upper()}": v for k, v in options.items()}}, clear=True), \
                mock.patch.object(settings, "gateway", lambda read=None: {"gateway"} if gateway else set()), \
                mock.patch.object(settings, "project_options", lambda *_: frozenset()), \
                mock.patch.object(settings, "own_values", lambda read=None: ()), \
                mock.patch.object(settings, "override_layers", lambda *_: {}), \
                mock.patch.object(settings.store, "load_entry", lambda *_: {"routing": switched, "named": drawn.asked, "effort": drawn.turn_effort}), \
                mock.patch.object(settings, "effort_layers", lambda *_: {}), \
                mock.patch.object(agents, "find", lambda *_, **__: drawn.definition), \
                mock.patch.object(calls, "last_run", lambda *_: call["last"] and drawn.earlier), \
                mock.patch.object(settings, "_set_by_project", lambda *_: {alias(n) for n in replaced}), \
                mock.patch.object(launch, "environ", lambda *_: {alias(n): v for n, v in shell.items()}), \
                mock.patch.object(launch, "claude_code", lambda path=False: claude):
            snap = object.__new__(settings.Snapshot)
            chosen = settings.resolve(reg, "s1", Path("/repo"), {})
            snap.__dict__.update(
                hook_input={**({"parent_model": parent} if parent else {}), **({"agent_id": "a1"} if nested else {})}, session_id=None, registry=reg,
                project=Path("/repo"), read={}, options=chosen, sends_ids=True, allowed=allowlist.from_layers(raw, chosen.provider), claude_code=claude,
                session_model=session, _where="w", _listed_at="l", _profile_region=profile if chosen.provider == "bedrock" and not (
                    region.get("AWS_REGION") or region.get("AWS_DEFAULT_REGION")) else "", declared=declared,
                health=SimpleNamespace(healthy=lambda n: n not in down, has_alias=lambda n: n in older, alias_older=lambda n, _: older[n],
                                       alias_behind=lambda n, _: n in behind))
            want = {**seen(snap, ask), "call": answered(snap, call, parent, nested), "learned": taught(snap, *ask["learn"]), "notes": None if nested else noted(snap, call, parent, ask["wanted"]),
                    "after": after(snap, call, parent, nested, ask), "session": checked(snap, ask), "report": reported(snap, down, behind)}
        yield {"kind": "setup", "user": user, "project": project, "options": options, "env": pairs(env), "own": [], "sources": raw, "read": bool(raw), "declared": pairs(declared),
               "claudeCode": list(claude), "parent": parent, "nested": nested, "sessionModel": session, "gateway": gateway, "switched": switched,
               "health": {"down": down, "older": older, "behind": behind}, "pins": pairs(pins),
               "ownPins": [*([n, v] for n, v in pins.items() if n not in replaced), *map(list, shell.items())],
               "region": {"prefix": region.get("ANTHROPIC_BEDROCK_REGION_PREFIX", ""), "names": [region.get("AWS_REGION", ""), region.get("AWS_DEFAULT_REGION", "")],
                          "profile": snap._profile_region}, "ask": ask, "call": call, "want": want}


def noted(snap, call, parent, wanted):
    """The table, the hand-off texts and the line on a model the prompt names, for a main conversation on `parent`."""
    from unittest import mock
    from modelrouter import hooks, intake, request, spawn
    main = {"session_id": "s1", "session_effort": call["sessionEffort"], "managed_pins": call["managed"], "project_pins": call["projectPins"],
            "policy_unread": call["policyUnread"], **({"parent_model": parent} if parent else {})}
    was = dict(snap.__dict__)
    snap.__dict__["hook_input"] = main
    try:
        with mock.patch.object(type(snap), "with_parent", lambda self, *_: self), mock.patch.object(intake, "is_user_prompt", lambda *_: True), \
                mock.patch.object(request, "named_model", lambda *_: wanted):
            top = spawn.first_top(main, snap, parent) if snap.registry.family(parent) else (None, False, None)
            texts = hooks._delegate(snap.options, snap.registry, *top, snap=snap)
            return {"top": list(top), "table": hooks._table(snap.options, snap.registry, *top, snap=snap), "stages": hooks._stages(snap.options),
                    "handOff": [texts[key] for key in ("note", "acted_note", "alone", "acted_alone")],
                    "refusal": [texts.get("deny"), texts.get("acted_deny")], "named": hooks._named(main, snap, "x")}
    finally:
        snap.__dict__.clear()
        snap.__dict__.update(was)


def reported(snap, down, ran):
    """The policy table's rows and each model's state, with the models in `ran` as the ones an agent last ran on."""
    from unittest import mock
    from modelrouter import report
    table = snap.health
    table.last_ran_as, table.why_routed_around = (lambda n: n if n in ran else None), (lambda n: "it failed" if n in down else None)
    snap.__dict__.update(effort_lock=snap.allowed.locked_effort())
    with mock.patch.object(report, "_held_back", lambda *_: []), mock.patch.object(report, "lock_rows", lambda: []), \
            mock.patch.object(report.store, "set_aside", lambda: []), mock.patch.object(report.store, "newer_files", lambda: []):
        levels = [[pick.model, report._effort(snap, pick)] for pick in map(snap.pick, LEVELS)]
        models = report.models_data(snap)
    return {"levels": levels, "strongest": models["strongest_in_use"], "models": [[m["model"], m["last_ran_as"], m["status"], m["detail"]] for m in models["models"]]}


def checked(snap, ask):
    """The session check for a session that starts on each of several models, and the effort it is taken to run at."""
    from unittest import mock
    from modelrouter import registry, session
    out, newest_id = [], registry.Registry.newest_id
    given = {"hook_input", "registry", "project", "read", "sends_ids", "allowed", "claude_code", "_where", "_listed_at", "_profile_region", "declared", "health"}
    for model in ask["models"]:
        # The conversation is the one the question is about.
        own = object.__new__(type(snap))
        own.__dict__.update({k: v for k, v in snap.__dict__.items() if k in given}, hook_input={"parent_model": model}, session_model=model, session_id="s1",
                            options=replace(snap.options, mode="auto", session_check="ask"), effort_lock=snap.allowed.locked_effort())
        # The mod names a version in the provider's own form as a call does; the check here never did.
        with mock.patch.object(session, "_argv", lambda *_: []), mock.patch.object(session, "_effort_flag", lambda *_: ask["flag"]), \
                mock.patch.object(session.store, "load_entry", lambda *_: {}), mock.patch.object(session.store, "mutate_entry") as marked, \
                mock.patch.object(registry.Registry, "newest_id", lambda self, *a: newest_id(self, *a[:4], model)):
            question, entry = session.check(own, model, ask["locked"]), {}
        marked.call_args[0][2](entry)
        out.append({"running": entry.get("estimate"), "old": session.older(own, model), "ask": question or None})
    return out


def taught(snap, name, ran_as):
    from unittest import mock
    from modelrouter import health
    with mock.patch.object(health, "saw_alias") as alias, mock.patch.object(health, "saw_behind") as behind:
        snap.learn(name, ran_as)
    return {key: seen.call_args[0][1] for key, seen in (("alias", alias), ("behind", behind)) if seen.called}


def outages(count, seed):
    """COUNT rows of results, each with what the model health record says after every one of them."""
    from unittest import mock
    from modelrouter import health, store
    rng, one = random.Random(seed), random.Random(seed).choice
    errors = ["not_found_error: model: x", "API Error: 529 overloaded", "code model_not_found", "Google Cloud authentication failed for x",
              "AWS authentication failed: enable this model", "AWS authentication failed: expired", "Agent type 'x' not found. Available agents: not_found_error", ""]
    names = ["haiku", "opus", "claude-opus-5-6"]
    for _ in range(count):
        state, now, steps, out = {}, 1_000_000, [], []
        for _ in range(rng.randint(1, 9)):
            now += one([1, 60, 3600, 86399, 86400, 86401, -5000])
            name, error = one(names), one(errors)
            step = {"do": "failed", "error": error, "isId": name == "claude-opus-5-6"} if rng.random() < .55 else \
                {"do": "ran", "ranAs": one([*IDS, "bad name!"]), "family": one(["haiku", "opus", "sonnet"]), "was": one([None, "haiku", "sonnet"])}
            with mock.patch.object(store, "update_state", lambda change: change(state)), mock.patch.object(store, "load_state", lambda: state), \
                    mock.patch.object(store, "now", lambda: now):
                counts = health.is_refusal(error) if step.get("isId") else health.is_model_error(error)
                if step["do"] == "ran":
                    health.ran(name, config.plain(step["ranAs"], config.HIDDEN), step["family"], False, untouched=step["was"])
                elif counts:
                    health.failed(name, error, newest=step["isId"])
                table = health.load()
                out.append([[table.healthy(n), table.why_routed_around(n), int(table._info(n).get("fail") or 0), table._info(n).get("last_model")] for n in names])
            if step["do"] == "ran" or counts:
                steps.append({**step, "name": name, "now": now * 1000})
            else:
                out.pop()
        yield {"kind": "health", "steps": steps, "want": {"out": out}}


WORDS = ["use opus", "Use Opus", "use the sonnet model", "please use haiku", "please, use opus 5.6", "use opus-5-6 agents", "using opus", "with fable", "don't use opus",
         "never go to haiku", "use claude opus", "use", "opus", "on sonnet", "on opus agents", "via haiku", "fix the bug", "for this", "now", "instead", "and then", "at high",
         "the", "please", "titan", "use titan", "it's", "a/b", "C:\\x", "user", "use opusplan", "not", "without", "use sonnet for the tests, opus for the rest"]
MARKS = [" ", " ", " ", " ", " ", ". ", ", ", "? ", "! ", "\n", "\n\n", ".", "...", " `", "` ", "```", "\n```\n", '"', " '", "' ", "\n> ", "\n/", "\n    ", "\t", "~~~", "\x00", "/", "“", "”",
         "<pasted_content>", "</pasted_content>", "<ide_selection>", "</ide_selection>", "<ide_opened_file>", "<system-reminder>", "</system-reminder>", "<task>", "<bash-input",
         "</ task-notification >", "\r\n", ";", " - ", "?!"]


def prompts(count, seed):
    """COUNT random prompts, each with the model it asks for and the one it may name."""
    from modelrouter import request
    rng = random.Random(seed)
    base = config.base_config()
    yield {"kind": "base", "base": base}
    built_ = [(p, config.build(base, {}, p)) for p in ({}, {"models": {"titan": {"strength": 3}}})]
    for _ in range(count):
        project, reg = rng.choice(built_)
        text = "".join(rng.choice(WORDS if rng.random() < .55 else MARKS) + (" " if rng.random() < .5 else "") for _ in range(rng.randint(1, 9)))
        yield {"kind": "prompt", "project": project, "text": text, "want": {"asked": request.asked_model(reg, text), "named": request.named_model(reg, text)}}


def answered(snap, call, parent, nested):
    """What the mod path answers for one call, with the facts it decided on and the run that goes on record."""
    from unittest import mock
    from modelrouter import allowlist, mod, spawn
    snap.__dict__.update(unread=tuple(call["unread"]), start=call["start"], effort_lock=snap.allowed.locked_effort())
    hook = {"session_id": "s1", "tool_input": {"subagent_type": call["agent"], **call["toolInput"]}, "kind": call["kind"], "agent_id": "a1" if nested else None,
            "session_effort": call["sessionEffort"], "effort": {"level": call["spawnerEffort"]}, "managed_pins": call["managed"],
            "project_pins": call["projectPins"], "policy_unread": call["policyUnread"], **({"parent_model": parent} if parent else {})}
    spawned = spawn.decide(hook, snap)
    with mock.patch.object(spawn, "record") as record, mock.patch.object(mod.settings, "Snapshot", lambda *_: snap), \
            mock.patch.object(allowlist, "remember"):
        reply = mod.spawn({**hook, "agent_id": None, "parent_agent_id": hook["agent_id"]})
    facts, decision = spawned.facts, spawned.decision
    model = None if router.is_fork(facts.agent, facts.definition) else decision["model"] or decision["was"]
    said = {"dropModel" if k == "drop_model" else k: v for k, v in (reply or {}).items() if k not in ("ok", "reason") and v is not None}
    return {"facts": {**told(facts), "toolInput": call["toolInput"]}, "decision": answer(decision), "sent": record.call_args[0][2],
            "answer": {"effort": None, **said} if said or reply else None,
            "run": {"level": plain(decision["level"]), "model": model, "effort": spawn.effort_at(decision["effort"], model, facts, snap)}}


def after(snap, call, parent, nested, ask):
    """What Claude reads after the call failed on its model, and after an agent ran on several."""
    from types import SimpleNamespace
    from unittest import mock
    from modelrouter import calls, health, hooks, settings, transcript
    hook = {"session_id": "s1", "tool_input": {"subagent_type": call["agent"], **call["toolInput"]}, "kind": call["kind"], "agent_id": "a1" if nested else None,
            "session_effort": call["sessionEffort"], "effort": {"level": call["spawnerEffort"]}, "managed_pins": call["managed"],
            "project_pins": call["projectPins"], "policy_unread": call["policyUnread"], "agent_type": call["agent"], **({"parent_model": parent} if parent else {})}
    said = lambda out: out and out["hookSpecificOutput"]["additionalContext"]  # noqa: E731
    returned = SimpleNamespace(note=calls.ROUTED_AROUND if ask["later"] else calls.MODEL_FAILED, route=None, asked=ask["wanted"])
    # The offers come from the models usable here: the hook also listed one whose name a setting moves outside the limits.
    rows = SimpleNamespace(models=lambda: ask["ids"][:2], replied=lambda: ask["ids"][2:])
    with mock.patch.object(settings, "Snapshot", lambda *_: snap), mock.patch.object(hooks, "_outcome", lambda *_, **__: SimpleNamespace(key="k")), \
            mock.patch.object(hooks, "_settled"), mock.patch.object(hooks.mod, "moved", lambda *_: False), mock.patch.object(calls, "returned", lambda *_: returned), \
            mock.patch.object(health, "load", lambda *_: snap.health), \
            mock.patch.object(type(snap.registry), "available", lambda *_, **__: snap.usable), mock.patch.object(transcript, "rows", lambda *_: rows):
        return {"offer": said(hooks.agent_failed(hook)), "moved": hooks._switched(hook, snap, None)}


def seen(snap, ask):
    from dataclasses import replace as change
    reg, lists, o, near = snap.registry, snap.allowed, snap.options, snap._near
    names = list(reg.models)
    each = lambda check: [check(n, i) for i in ask["ids"] for n in names]  # noqa: E731
    order = lambda table: sorted(pairs(table), key=json.dumps)  # noqa: E731
    own = change(lists, efforts=tuple(e for e in lists.efforts if e[0] not in ("project", "local")))
    given = ask["given"]
    return {
        "options": {new: plain(getattr(o, old)) for old, new in {**SETTINGS, "saved_mode": "savedMode", "delegation": "delegation", "session_check": "sessionCheck",
                                                                 "session_family": "sessionFamily", "verify_gate": "verifyGate", "agent_teams": "agentTeams",
                                                                 "floor_ignored": "floorIgnored"}.items()},
        "allow": plain(lists.allow), "deny": plain(lists.deny), "exact": lists.exact, "ids": order(dict(lists.ids)), "locked": lists.locked_effort(),
        "open": sorted(lists.permitted(reg)), "permits": each(lambda n, i: lists.lists_permit(reg, n, i)), "permitsId": each(lambda n, i: lists.permits_id(reg, n, i)),
        "mapsOther": each(lambda n, i: lists.maps_other(reg, n, i)), "permitsAlias": each(lambda n, i: lists.alias_permits(reg, n, i, near)),
        "permitsTarget": each(lambda n, i: lists.target_permits(reg, n, i, given)), "permitsStep": each(lambda n, i: bool(lists.step_permits(reg, n, i, near, given))),
        "ownId": each(lambda n, i: lists.own_id(reg, n, i, near)), "listRuns": each(lambda n, i: lists.alias_runs(reg, n, i, ask["later"], near)),
        "effortCap": each(lambda n, i: lists.effort_cap(reg, n, i)), "savedEffort": each(lambda n, i: lists.saved_effort(reg, n, i)),
        "ownEffort": each(lambda n, i: own.saved_effort(reg, n, i)),
        "older": order(snap.older), "unsure": sorted(snap.unsure), "sendable": sorted(snap.sendable), "lagging": sorted(snap.lagging),
        "heldOut": sorted(snap.held_out), "permitted": sorted(snap.permitted), "usable": snap.usable, "runs": order(snap.runs), "movedBy": order(snap.moved_by),
        "projectMoves": sorted(snap.project_moves), "nearFamily": snap.near_family, "placed": [snap.placed(near or None), snap.placed(near or None, True)],
        "aliasRuns": [snap.alias_runs(n) for n in names], "newestId": [[snap.newest_id(n), snap.newest_id(n, own=True)] for n in names],
        "runsAs": [[snap.runs_as(n), snap.runs_as(n, sent=False), snap.runs_as(n, spawned=True)] for n in [*names, *ask["ids"]]],
        "stepName": [snap.step_name(n, ask["cap"], ask["floor"]) for n in names]}


def main(count, seed, kind="calls"):
    if kind != "calls":
        for line in {"configs": configs, "setups": setups, "health": outages, "prompts": prompts}[kind](count, seed):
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
