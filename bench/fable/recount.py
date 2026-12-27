"""recount.py prints the reading of this round again, from runs.csv and conversations.csv, with the round's own rule (rule.py) and reading (read.py). Below it stand
the page's other figures, which were worked out after the result was known. docs/BENCHMARK_FABLE_5.2.md has both. No paid call, and Python's standard library alone."""
import collections, contextlib, csv, io, sys, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import conf, rule  # noqa: E401,E402

NAMES = {"plain-medium": "medium, without", "plugin-medium": "medium, with", "plain-xhigh": "xhigh, without", "plugin-xhigh": "xhigh, with"}
KINDS = {"work-out": "Work an answer out of the files", "review-change": "Review a change", "build-change": "Build a change", "find-and-fix": "Find a cause and fix it"}
PAIRS = {"medium": ("plain-medium", "plugin-medium"), "xhigh": ("plain-xhigh", "plugin-xhigh"), "xhigh with against medium without": ("plain-medium", "plugin-xhigh")}


def table(name: str) -> list:
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load() -> list:
    """Each line of runs.csv in the shape that read.py takes. What a run said and wrote isn't in the files, and nothing here needs it."""
    who = collections.defaultdict(list)
    for w in table("conversations.csv"):
        who[w["step"], w["task"], w["side"], w["run"]].append({"who": w["who"], "kind": w["kind"], "usd": float(w["usd"]), "models": {w["model"]: float(w["usd"])}, "efforts": {w["effort"]: int(w["requests"])}})
    return [{**r, "arm": r["side"], "run": int(r["run"]), "aside": r["aside"] or None, "usd": float(r["usd"]), "told": float(r["usd_told"] or 0), "turns": r["sessions"].split(), "solved": r["solved"] == "1",
             "visible_ok": r["visible_ok"] == "1", "thin": r["thin"] == "1", "agents": int(r["agents"] or 0), "seconds": int(r["seconds"] or 0), "refused": int(r["refused"] or 0), "unseen": int(r["refused_unseen"] or 0),
             "grade": {"verdict": r["grade"], "score": {k: int(r[k]) for k in ("found", "of", "stray")} if r["of"] else None},
             "who": [] if r["aside"] else who[r["step"], r["task"], r["side"], r["run"]]} for r in table("runs.csv")]


def reading(runs: list) -> str:
    # read.py takes the runs from the round's folder, through two files that hold the money and the sessions. Here they come from runs.csv.
    # The gate is left out: it tried the follow-up and the prices before the round, and no figure rests on it.
    sys.modules["step"] = types.SimpleNamespace(rows=lambda step: [r for r in runs if r["step"] == step != "gate" and not r["aside"]], closed=lambda step: True, ASIDE=HERE,
                                                groups=lambda step: [(t, []) for t in conf.tasks()])
    sys.modules["money"] = types.SimpleNamespace(lines=lambda path: [r for r in runs if r["step"] == path.stem != "gate" and r["aside"]])
    import read
    with contextlib.redirect_stdout(io.StringIO()) as out:
        read.main()
    return out.getvalue()


def compared(name: str, pairs: list) -> str:
    got = rule.compare(pairs)
    (r, lo, hi), (d, dlo, dhi) = got["ratio"], got["dollars"]
    return f"  {name}, {got['n']} tasks: {r:.2f} times (95% range {lo:.2f} to {hi:.2f}), in dollars a task {d:+.2f} ({dlo:+.2f} to {dhi:+.2f}), by the rule: {got['word']}"


def beside(runs: list) -> str:
    counted = [r for r in runs if r["step"] == "main" and not r["aside"]]
    by, twenty = {(r["task"], r["arm"]): r for r in counted}, [t["name"] for t in conf.TASKS]
    unmended = {t for t in twenty if any(not by[t, a]["visible_ok"] for a in conf.ARMS)}

    def charged(task, arm):
        return rule.until_solved(by[task, arm]["usd"], by[task, arm]["visible_ok"], by[task, "plain-" + arm.split("-")[1]]["usd"])

    def spent(task, arm):
        return by[task, arm]["usd"]

    out = ["", "BESIDE THE RULE, worked out after the result was known", "", "Cost until solved, all tasks together"]
    out += [f"  {NAMES[a]}: ${sum(charged(t, a) for t in twenty):.2f}, spent ${sum(spent(t, a) for t in twenty):.2f}" for a in conf.ARMS]
    out += [f"  {name}: {sum(charged(t, b) < charged(t, a) for t in twenty)} of {len(twenty)} tasks cost less" for name, (a, b) in PAIRS.items()]
    out += ["", "Only what each run spent, with nothing charged for an unsolved one"] + [compared(name, [(spent(t, a), spent(t, b)) for t in twenty]) for name, (a, b) in PAIRS.items()]
    out += ["", f"Without the tasks that a side never finished ({', '.join(sorted(unmended))})"]
    out += [compared(name, [(spent(t, a), spent(t, b)) for t in twenty if t not in unmended]) for name, (a, b) in PAIRS.items()]
    out += ["", "Only the tasks where no tool call was refused on either side, spending alone"]
    calls = lambda r: r["refused"] + r["unseen"]  # noqa: E731
    for name, (a, b) in list(PAIRS.items())[:2]:
        out.append(compared(name, [(spent(t, a), spent(t, b)) for t in twenty if not calls(by[t, a]) + calls(by[t, b])]))
    out += ["", "By kind of work, cost until solved"]
    for command, kind in KINDS.items():
        mine = [t["name"] for t in conf.TASKS if t["command"] == command]
        out.append(f"  {kind}, {len(mine)} tasks: " + ", ".join(f"${sum(charged(t, a) for t in mine):.2f}" for a in conf.ARMS))
    out += ["", "Who did the work on the 20 tasks, by what was spent"]
    for a in conf.ARMS:
        who, agents = [w for t in twenty for w in by[t, a]["who"]], collections.defaultdict(list)
        for w in who:
            if w["who"] == "agent":
                agents[next(iter(w["models"])), next(iter(w["efforts"]))].append(w["usd"])
        out.append(f"  {NAMES[a]}: main ${sum(w['usd'] for w in who if w['who'] == 'main'):.2f}, agents {sum(map(len, agents.values()))} for ${sum(map(sum, agents.values())):.2f}: "
                   + ", ".join(f"{len(v)} on {m} at {e} for ${sum(v):.2f}" for (m, e), v in sorted(agents.items())))
    out += ["", "Runs that count, all 21 tasks"]
    for a in conf.ARMS:
        mine = [r for r in counted if r["arm"] == a]
        out.append(f"  {NAMES[a]}: refused tool calls {sum(r['refused'] for r in mine)} in the records and {sum(r['unseen'] for r in mine)} more in the transcripts, in {sum(calls(r) > 0 for r in mine)} runs; "
                   f"sessions stopped by time {sum(r['turns'].count('time') for r in mine)} in {sum('time' in r['turns'] for r in mine)} runs, for their price {sum(r['turns'].count('price') for r in mine)}")
    out += ["", "Runs that count as unsolved"]
    out += [f"  {r['step']}: {r['task']}, {NAMES[r['arm']]}: sessions ended by {', '.join(r['turns'])}, ${r['usd']:.2f} spent, its price limit ${float(r['price_limit']):.2f}, its check says {r['grade']['verdict']}"
            for r in runs if not r["aside"] and not r["solved"]]
    out += ["", "Runs whose price by the transcripts is more than a cent under Claude Code's own total"]
    out += [f"  {r['step']}: {r['task']}, {NAMES[r['arm']]}: ${r['usd']:.2f} here, ${r['told']:.2f} there" for r in runs if not r["aside"] and r["told"] - r["usd"] > .01]
    out += ["", "Runs set aside"]
    aside = [r for r in runs if r["aside"]]
    for why, many in collections.Counter((r["step"], r["aside"]) for r in aside).most_common():
        mine = [r for r in aside if (r["step"], r["aside"]) == why]
        out.append(f"  {why[0]}, {why[1]}: {many}, " + ", ".join(f"{NAMES[a]} {sum(r['arm'] == a for r in mine)}" for a in conf.ARMS) + f", ${sum(r['usd'] for r in mine):.2f}, {sum(not r['usd'] for r in mine)} of them spent nothing")
    out += ["", "Money at list price"] + [f"  {s}: ${sum(r['usd'] for r in runs if r['step'] == s and not r['aside']):.2f} for runs that count, ${sum(r['usd'] for r in runs if r['step'] == s and r['aside']):.2f} for runs set aside"
                                         for s in dict.fromkeys(r["step"] for r in runs)]
    return "\n".join(out)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    all_ = load()
    print(reading(all_) + beside(all_))
