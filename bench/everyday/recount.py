"""recount.py prints the reading of this round again, from runs.csv, with the round's own rule (rule.py) and reading (read.py).
The sentences in the rule's own words and the table of every task in docs/BENCHMARK_OPUS_5.6_2026-12-26.md come from what it prints. Below them it prints what else the page works out
from the same runs, in the page's words. No paid call, and Python's standard library alone."""
import contextlib, csv, io, math, statistics, sys, types
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(r: dict) -> dict:
    """One line of runs.csv in the shape that read.py takes. What a run said and wrote isn't in the file, and nothing here needs it."""
    turns = [{"ended_by": None, "denied": 0, "seconds": 0} for _ in range(int(r["answers"]))]
    if turns:
        turns[-1].update(ended_by=r["ended"] or None, denied=int(r["refused"]), seconds=int(r["seconds"]))
    who = [{"who": "main", "usd": 0.0, "models": dict.fromkeys(r["ran_on"].split(), 0.0)}]
    who += [{"who": "agent", "usd": float(r["agents_usd"]) / int(r["agents"]), "models": {}} for _ in range(int(r["agents"]))]
    return {"id": f"{r['task']}~{r['side']}~{r['run']}", "task": r["task"], "arm": r["side"], "run": int(r["run"] or 0), "aside": r["aside"] or None, "usd": float(r["usd"]),
            "unseen": float(r["usd_unseen"]), "solved": r["solved"] == "1", "visible_ok": r["visible_ok"] == "1", "thin": r["thin"] == "1", "agents": int(r["agents"]), "turns": turns, "who": who}


def reading() -> str:
    with open(HERE / "runs.csv", newline="", encoding="utf-8") as f:
        runs = [run(r) for r in csv.DictReader(f)]
    # read.py takes the runs from the round's folder, through two files that hold the money and the sessions. Here they come from runs.csv.
    sys.modules["step"] = types.SimpleNamespace(rows=lambda step: [r for r in runs if not r["aside"]], closed=lambda step: True, ASIDE=HERE)
    sys.modules["money"] = types.SimpleNamespace(lines=lambda path: [r for r in runs if r["aside"]])
    sys.path.insert(0, str(HERE))
    import read
    read.held = lambda: ""  # it compares files of the machine that the round ran on
    with contextlib.redirect_stdout(io.StringIO()) as out:
        read.main()
    return out.getvalue()


def beside() -> list:
    """What the page says beside the rule's own words. All of it was worked out after the result was known, so it proves nothing by itself."""
    import rule
    mean, sides, by = statistics.mean, ("plain", "plugin", "sonnet"), {}
    with open(HERE / "runs.csv", newline="", encoding="utf-8") as f:
        rows = [{**r, "usd": float(r["usd"]), "seconds": float(r["seconds"] or 0), "solved": r["solved"] == "1"} for r in csv.DictReader(f)]
    for r in rows:
        if not r["aside"]:
            by.setdefault(r["task"], {}).setdefault(r["run"], {})[r["side"]] = r
    by = {t: blocks for t in by if (blocks := [b for b in by[t].values() if len(b) == 3])}
    usd = {t: {s: mean(rule.until_solved(b[s]["usd"], b[s]["solved"], mean(x["plain"]["usd"] for x in by[t])) for b in by[t]) for s in sides} for t in by}
    every, less = [b for t in by for b in by[t]], lambda ratio: f"{abs(100 * (1 - ratio)):.0f}% {'less' if ratio < 1 else 'more'}"
    all_usd, won = {s: sum(usd[t][s] for t in by) for s in sides}, {s: sum(b[s]["solved"] for b in every) for s in sides}
    ratio, seconds = {t: usd[t]["plugin"] / usd[t]["plain"] for t in by}, {t: {s: mean(b[s]["seconds"] for b in by[t]) for s in sides} for t in by}
    got = rule.compare([(usd[t]["plain"], usd[t]["plugin"]) for t in by])
    alone = [rule._word([(usd[t]["plain"], usd[t]["plugin"]) for t in by if t != out]) for out in by]
    fewer = lambda tasks, side="plugin": 100 * rule.quality([tuple([b[s]["solved"] for b in by[t]] for s in ("plain", side)) for t in tasks])["worse"]  # noqa: E731
    share = [mean(b["plugin"]["solved"] for b in by[t]) - mean(b["plain"]["solved"] for b in by[t]) for t in by]
    left = {t: sum("opus" not in b["plugin"]["ran_on"] for b in by[t]) for t in by}
    always, never, some = [t for t in by if left[t] == len(by[t])], [t for t in by if not left[t]], [t for t in by if 0 < left[t] < len(by[t])]
    costs = lambda tasks: f"{math.exp(mean(math.log(ratio[t]) for t in tasks)):.2f} times"  # noqa: E731
    saved = lambda tasks: sum(usd[t]["plain"] - usd[t]["plugin"] for t in tasks)  # noqa: E731
    gone, lost = [b for b in every if "opus" not in b["plugin"]["ran_on"]], [t for t in by for b in by[t] if b["plain"]["solved"] and not b["plugin"]["solved"]]
    worst, times = max(sorted(set(lost)), key=lost.count, default=""), {s: rule.compare([(seconds[t]["plain"], seconds[t][s]) for t in by])["ratio"] for s in ("plugin", "sonnet")}
    longer = {s: sum(seconds[t][s] for t in by) / sum(seconds[t]["plain"] for t in by) for s in times}
    dollars = lambda x: f"{'-' if x < 0 else ''}${abs(x):.3f}"  # noqa: E731
    n, tasks = len(every), len(by)
    return [
        f"Opus 5.6 alone: ${all_usd['plain']:.2f}, {won['plain']} of {n} runs solved",
        *(f"{name}: ${all_usd[s]:.2f}, {less(all_usd[s] / all_usd['plain'])}, {won[s]} solved" for s, name in (("plugin", "With Model Router"), ("sonnet", "Plain Sonnet 5.6"))),
        f"They cost ${sum(r['usd'] for r in rows):.2f} at list price",
        f"| Costs less: upper limit of the mean ratio | Below 1 | {got['ratio'][2]:.3f} |",
        f"| Costs less: upper limit of the mean difference in dollars a task | Below $0 | {dollars(got['dollars'][2])} |",
        f"| Costs less: both also with any one task left out | {tasks} of {tasks} times | {alone.count(rule.LESS)} of {tasks} times |",
        f"| Costs more: lower limit of the mean ratio | Above 1 | {got['ratio'][1]:.3f} |",
        f"| Costs more: lower limit of the mean difference in dollars a task | Above $0 | {dollars(got['dollars'][1])} |",
        f"| Costs more: both also with any one task left out | {tasks} of {tasks} times | {alone.count(rule.MORE)} of {tasks} times |",
        f"| Solves fewer: upper limit of the difference in solved runs | Below 0 in 100 | {100 * rule.limits(share)[2]:+.1f} in 100 |",
        f"an exact one over the {n} pairs of runs, here {100 * (rule.most(len(lost), n) - sum(b['plugin']['solved'] and not b['plain']['solved'] for b in every) / n):.1f} in 100",
        f"the ordinary mean gives {less(mean(ratio.values()))}, and the middle task cost {less(statistics.median(ratio.values()))}",
        *(f"{100 * (1 - rule.most(n - won[s], n)):.1f}% to {100 * rule.most(won[s], n):.1f}% {name}" for s, name in (("plain", "on Opus alone"), ("plugin", "with Model Router"), ("sonnet", "on Sonnet"))),
        f"{less(rule.compare([(usd[t]['plain'], usd[t]['sonnet']) for t in by])['ratio'][0])} a task, and at most {fewer(by, 'sonnet'):.1f} in 100 fewer solved",
        *([f"{len(always)} tasks that went to Sonnet every time.** They cost {costs(always)} as much, and hold {100 * saved(always) / saved(by):.0f}% of the dollars saved"] if always else []),
        *([f"The {len(never)} that stayed on Opus every time cost {costs(never)} as much"] if never else []),
        *([f"The other {len(some)} came to {costs(some)}"] if some else []),
        f"That was so in {len(lost)} of the {n} pairs of runs",
        f"Of the {len(gone)} runs that went to Sonnet {sum(b['plugin']['solved'] for b in gone)} were solved, and {sum(b['plain']['solved'] for b in gone)} on Opus in the same rounds",
        *([f"The {len(always)} tasks that always went there can't rule out {fewer(always):.1f} in 100 fewer"] if len(always) > 1 else []),
        *([f"Without `{worst}` that is {fewer([t for t in always if t != worst]):.1f}"] if worst in always and len(always) > 2 else []),
        "a task took {:.2f} times as long with Model Router as on Opus alone (95% range {:.2f} to {:.2f})".format(*times["plugin"]) + ", and {:.2f} times on plain Sonnet ({:.2f} to {:.2f})".format(*times["sonnet"]),
        f"All sessions together took {longer['plugin']:.2f} times as long with Model Router, and {longer['sonnet']:.2f} times on plain Sonnet",
    ]


if __name__ == "__main__":
    print(reading())
    print("beside the rule's words, worked out after the result was known:", *beside(), sep="\n  ")
