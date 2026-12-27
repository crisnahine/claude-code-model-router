"""recount.py prints the reading of this round again, from runs.csv and conversations.csv, with the round's own rule (rule.py) and reading (read.py). Below it stand
the other figures of the round's page, which prove nothing by themselves. `recount.py json` prints all that the page is filled with. No paid call, standard library alone."""
import collections, contextlib, csv, io, json, sys, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
try:
    import fcntl  # noqa: F401
except ImportError:  # Windows has none, and nothing is locked here
    sys.modules["fcntl"] = types.ModuleType("fcntl")
import conf, money, read, rule, step  # noqa: E401,E402

SIDES = {"plain": "without", "plugin": "with"}
KINDS = {"work-out": "Work an answer out of the files", "review-change": "Review a change", "build-change": "Build a change", "find-and-fix": "Find a cause and fix it"}
MODELS = {"claude-fable-5-2": "Fable 5.2", "claude-opus-5-6": "Opus 5.6", "claude-sonnet-5-6": "Sonnet 5.6", "claude-haiku-5-5": "Haiku 5.5"}


def table(name: str) -> list:
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load() -> list:
    """Each line of runs.csv in the shape that read.py takes. What a run said and wrote isn't in the files, and nothing here needs it."""
    who = collections.defaultdict(list)
    for w in table("conversations.csv"):
        who[w["step"], w["task"], w["side"], w["run"]].append({"who": w["who"], "kind": w["kind"], "usd": float(w["usd"]), "models": dict.fromkeys(w["model"].split("+")), "efforts": dict.fromkeys(w["effort"].split("+"))})
    pair = lambda v: [float(x) for x in v.split("/")] if v else None  # noqa: E731
    return [{**r, "arm": r["side"], "run": int(r["run"] or 0), "aside": r["aside"] or None, "usd": float(r["usd"]), "solved": r["solved"] == "1", "visible_ok": r["visible_ok"] == "1", "thin": r["thin"] == "1",
             "agents": int(r["agents"] or 0), "seconds": int(r["seconds"] or 0), "refused": int(r["refused"] or 0), "load_start": pair(r["load_start"]), "load_end": pair(r["load_end"]),
             "turns": [{"ended": e, "left": int(n)} for e, n in zip(r["sessions"].split(), r["left"].split())],
             "grade": {"verdict": r["grade"], "score": {k: int(r[k]) for k in ("found", "of", "stray")} if r["of"] else None},
             "who": [] if r["aside"] else who[r["step"], r["task"], r["side"], r["run"]]} for r in table("runs.csv")]


def reading(runs: list) -> str:
    """What read.py says of the round once it is over. The gate is left out: it tried the follow-up and the prices before the round, and no figure rests on it."""
    step.rows = lambda name: [r for r in runs if r["step"] == name != "gate" and not r["aside"]]
    step.closed, step.ASIDE = lambda name: True, HERE
    money.lines = lambda path: [r for r in runs if r["step"] == path.stem != "gate" and r["aside"]]
    with contextlib.redirect_stdout(io.StringIO()) as out:
        read.main()
    return out.getvalue()


def figures(runs: list) -> dict:
    """All that the page is filled with, once reading() has run."""
    got, said = read.verdict(), collections.defaultdict(list)
    for line in reading(runs).splitlines():
        if line.startswith(("VERDICT  ", "QUALITY  ", "COST     ", "SOLVED   ", "ALWAYS   ")):
            said[line[:9].strip()].append(line[9:])
    tasks, twenty = got["tasks"], {t["name"]: t["command"] for t in conf.TASKS}
    base = {t: arms for t, arms in tasks.items() if t in twenty}
    counted = [(a, arms[a]) for arms in tasks.values() for a in conf.ARMS]
    many = lambda test: {a: sum(bool(test(r)) for b, r in counted if b == a) for a in conf.ARMS}  # noqa: E731
    total = lambda f, names=base: {a: sum(f(tasks[t], a) for t in names) for a in conf.ARMS}  # noqa: E731
    spent = lambda arms, a: arms[a]["usd"]  # noqa: E731
    plain = lambda c: {"n": c["n"], "word": c["word"], "ratio": c.get("ratio"), "dollars": c.get("dollars")}  # noqa: E731
    ran = {}
    for a in conf.ARMS:
        who = [w for arms in base.values() for w in arms[a]["who"]]
        agents = [w for w in who if w["who"] == "agent"]
        on = collections.Counter("+".join(MODELS.get(m, m) for m in w["models"]) + " at " + "+".join(w["efforts"]) for w in agents)
        ran[a] = {"main": sum(w["usd"] for w in who if w["who"] == "main"), "agents": len(agents), "usd": sum(w["usd"] for w in agents), "on": on.most_common()}
    aside = collections.defaultdict(list)
    for r in runs:
        if r["aside"]:
            aside[r["aside"]].append(r["usd"])
    alone = {s: plain(rule.compare([(spent(v, f"plain-{s}"), spent(v, f"plugin-{s}")) for v in base.values()])) for s in conf.SESSIONS}
    days = sorted(r["started_at"][:10] for r in runs if r["started_at"] and r["step"] != "gate" and not r["aside"])
    return {
        "why": got["why"], "said": said, "costs": {k: plain(c) for k, c in got["costs"].items()}, "alone": alone, "sessions": conf.SESSIONS, "whole": len(tasks), "base": len(base), "of": len(conf.TASKS), "every": len(conf.TASKS + conf.HARD),
        "least": rule.LEAST, "hard": [t["name"] for t in conf.HARD if t["name"] in tasks], "lack": [t for t, _ in step.groups("main") if t not in tasks], "split": len(got["said"]),
        "until": total(read.cost), "spent": total(spent), "cheaper": {s: sum(read.cost(v, f"plugin-{s}") < read.cost(v, f"plain-{s}") for v in base.values()) for s in conf.SESSIONS},
        "solved": many(lambda r: r["solved"]), "never": many(lambda r: not r["visible_ok"]), "hidden": many(lambda r: r["visible_ok"] and not r["solved"]), "again": many(lambda r: len(r["turns"]) > 1),
        "time": many(lambda r: any(t["ended"] == "time" for t in r["turns"])), "dear": many(lambda r: any(t["ended"] == "price" for t in r["turns"])), "idle": many(lambda r: not r["agents"]), "gap": max((float(r["usd_gap"] or 0) for _, r in counted), default=0),
        "refused": {a: sum(r["refused"] for b, r in counted if b == a) for a in conf.ARMS}, "busy": many(lambda r: any(x and step.overloaded(x) for x in (r["load_start"], r["load_end"]))),
        "left": many(lambda r: any(t["left"] for t in r["turns"])), "who": ran,
        "kinds": {name: {"tasks": sum(twenty[t] == k for t in base), "usd": total(read.cost, [t for t in base if twenty[t] == k])} for k, name in KINDS.items()},
        "tasks": {t: {"kind": KINDS[conf.tasks()[t]["command"]], "hard": t not in twenty, "cells": {a: [read.cost(arms, a), arms[a]["solved"]] for a in conf.ARMS}} for t, arms in tasks.items()},
        "aside": {k: [len(v), sum(v)] for k, v in aside.items()}, "money": {s: [sum(not r["aside"] for r in runs if r["step"] == s), sum(r["usd"] for r in runs if r["step"] == s and not r["aside"])] for s in conf.CEILING},
        "days": [days[0], days[-1]] if days else [], "rules_hash": next((r["rules_hash"] for r in runs if r["rules_hash"]), "")}


def beside(f: dict) -> str:
    name = lambda a: f"{conf.SESSIONS[a.split('-')[1]]}, {SIDES[a.split('-')[0]]}"  # noqa: E731
    each = lambda what, show=str: ", ".join(f"{name(a)}: {show(f[what][a])}" for a in conf.ARMS)  # noqa: E731
    usd = lambda v: f"${v:,.2f}"  # noqa: E731
    out = ["", "beside the rule's words, worked out after the result was known", f"  cost until solved, {f['base']} tasks: {each('until', usd)}", f"  spent alone: {each('spent', usd)}"]
    out += [f"  {conf.SESSIONS[s]}: {n} of {f['base']} tasks cost less with it" for s, n in f["cheaper"].items()]
    out += [f"  {conf.SESSIONS[s]}, by what was spent alone: {c['ratio'][0]:.2f} times ({c['ratio'][1]:.2f} to {c['ratio'][2]:.2f}), {c['word']}" for s, c in f["alone"].items() if c["ratio"]]
    out += [f"  {kind}, {k['tasks']} tasks: " + ", ".join(usd(k["usd"][a]) for a in conf.ARMS) for kind, k in f["kinds"].items()]
    out += [f"  {name(a)}: main {usd(w['main'])}, {w['agents']} agents {usd(w['usd'])}: " + ", ".join(f"{n} on {m}" for m, n in w["on"]) for a, w in f["who"].items()]
    for what, words in (("solved", "runs solved"), ("never", "never finished as far as a person sees"), ("hidden", "failed by the task's check alone"), ("again", "with a follow-up"), ("time", "with a session ended by its time"), ("dear", "ended for their price"),
                        ("idle", "that started no agent"), ("refused", "refused tool calls"), ("busy", "begun or ended on an overloaded machine"), ("left", "that left jobs behind")):
        out.append(f"  {words}: {each(what)}")
    out.append(f"  the most by which a price differs from Claude Code's own total: {usd(f['gap'])}")
    out += [f"  set aside, {k}: {n} runs, {usd(v)}" for k, (n, v) in f["aside"].items()] + [f"  {s}: {n} runs that count, {usd(v)}" for s, (n, v) in f["money"].items()]
    return "\n".join(out)


if __name__ == "__main__":
    all_ = load()
    text = reading(all_)
    print(json.dumps(figures(all_), indent=1) if sys.argv[1:] == ["json"] else text + beside(figures(all_)))
