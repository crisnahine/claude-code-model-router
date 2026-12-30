"""recount.py reads the round on settings again, from runs.csv and prompts.csv, by the four rules beside it, and prints every table and verdict of
docs/BENCHMARK_SETTINGS_2026-12.md. With `json` it gives the figures that other pages quote. No paid call, and Python's standard library alone."""
import csv, json, math, sys
from pathlib import Path
from statistics import mean, median, stdev

HERE = Path(__file__).resolve().parent
NAMES = {"today": "`off`", "effort": "`prompt_effort: on`", "routing": "`session_routing: always`", "both": "Both", "plain-medium": "No plugin, at `medium`"}
ARGUED = "statuses-that-lead-to-a-refund"  # its check is right by the code as it runs, but a record from before could still have one of the statuses


def table(name: str) -> list:
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return [{**r, "usd": float(r["usd"])} for r in csv.DictReader(f)]


def t_at(p: float, df: int) -> float:
    """The point of Student's distribution under which a share p lies, by halving."""
    dens = lambda x: math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi) * (1 + x * x / df) ** (-(df + 1) / 2)  # noqa: E731
    def below(x):
        h = x / 2000
        return .5 + h / 3 * (dens(0) + dens(x) + 4 * sum(dens(h * i) for i in range(1, 2000, 2)) + 2 * sum(dens(h * i) for i in range(2, 2000, 2)))
    lo, hi = 0.0, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if below(mid) < p else (lo, mid)
    return lo


def spread(xs: list, share: float) -> tuple:
    half = t_at(1 - (1 - share) / 2, len(xs) - 1) * stdev(xs) / math.sqrt(len(xs))
    return mean(xs), mean(xs) - half, mean(xs) + half


def times(over: dict, under: dict, share: float = .95) -> tuple:
    """How many times as much a task costs: the geometric mean over the tasks, with its range."""
    return tuple(math.exp(x) for x in spread([math.log(over[t] / under[t]) for t in under], share))


def said(x: tuple) -> str:
    return f"{x[0]:.2f} times ({x[1]:.2f} to {x[2]:.2f})"


def cost(rows: list) -> dict:
    out = {}
    for r in rows:
        out.setdefault(r["task"], []).append(r["usd"])
    return {t: mean(us) for t, us in out.items()}


def solved(rows: list, field: str = "solved") -> int:
    return sum(r[field] == "1" for r in rows)


def minutes(rows: list) -> str:
    return f"{median(int(r['seconds']) for r in rows) / 60:.1f} min"


def of_tasks(rows: list) -> None:
    by = {a: [r for r in rows if r["arm"] == a] for a in ("today", "effort", "routing", "plain-medium")}
    base = cost(by["today"])
    print("## tasks\n\n| Setting | Solved | All 48 tasks | A task, against `off` | Middle time | Verdict |\n| :- | -: | -: | :- | -: | :- |")
    for a, mine in by.items():
        x, fewer = times(cost(mine), base, .975 if a in ("effort", "routing") else .95) if a != "today" else None, solved(by["today"]) - solved(mine)
        verdict = "" if a in ("today", "plain-medium") else "**Better**" if x[2] < 1 and fewer <= 1 else "Worse" if fewer >= 3 or x[0] >= 1 else "Undecided"
        print(f"| {NAMES[a]} | {solved(mine)} of {len(mine)} | ${sum(r['usd'] for r in mine):.2f} | {said(x) if x else '-'} | {minutes(mine)} | {verdict or '-'} |")
    print(f"\n`always` against `prompt_effort: on`: {said(times(cost(by['routing']), cost(by['effort'])))}")
    for a in ("today", "effort", "routing"):
        print(f"{NAMES[a]} against no plugin at `medium`: {said(times(cost(by[a]), cost(by['plain-medium'])))}")
    print("\n| Tasks | How many | `prompt_effort: on` | `session_routing: always` |\n| :- | -: | :- | :- |")
    for kind in ("easy", "medium", "hard"):
        some = {t: base[t] for t in {r["task"] for r in rows if r["kind"] == kind}}
        print(f"| {kind.capitalize()} | {len(some)} | " + " | ".join(said(times(cost(by[a]), some)) for a in ("effort", "routing")) + " |")
    print("\n| Task | Kind | `off` | `prompt_effort: on` | `session_routing: always` | No plugin, `medium` |\n| :- | :- | -: | -: | -: | -: |")
    kinds = {r["task"]: r["kind"] for r in rows}
    for t in sorted(base, key=lambda t: (("easy", "medium", "hard").index(kinds[t]), t)):
        cells = []
        for mine in by.values():
            r = next(r for r in mine if r["task"] == t)
            on = {"sonnet-medium": " S", "opus-medium": " m"}.get(r["ran_on"], "")
            cells.append(f"{r['usd']:.2f}{on}{'' if r['solved'] == '1' else ' (not solved)'}")
        print(f"| `{t}` | {kinds[t]} | " + " | ".join(cells) + " |")


def of_conversations(rows: list, prompts: list) -> None:
    by = {a: [r for r in rows if r["arm"] == a] for a in ("today", "effort", "routing", "both")}
    base, every = cost(by["today"]), {a: [p for p in prompts if p["arm"] == a] for a in by}
    print("\n## conversations\n\n| Setting | Solved | A conversation | Against `off` | Mean time | Verdict |\n| :- | -: | -: | :- | -: | :- |")
    for a, mine in by.items():
        x, fewer = times(cost(mine), base, 1 - .05 / 3) if a != "today" else None, 100 * (solved(every["today"]) - solved(every[a])) / len(every[a])
        verdict = "-" if not x else "**Better**" if x[2] < 1 and fewer <= 2 else "Worse" if fewer >= 6 or x[0] >= 1 else "Undecided"
        print(f"| {NAMES[a]} | {solved(every[a])} of {len(every[a])} | ${mean(r['usd'] for r in mine):.2f} | {said(x) if x else '-'} | {mean(int(r['seconds']) for r in mine) / 60:.0f} min | {verdict} |")
    print(f"\nBoth against `prompt_effort: on`: {said(times(cost(by['both']), cost(by['effort'])))}")
    print(f"`always` against `prompt_effort: on`: {said(times(cost(by['routing']), cost(by['effort'])))}")
    print("\n| Setting | 1st prompt | 2nd | 3rd | 4th | 5th | 6th |\n| :- | -: | -: | -: | -: | -: | -: |")
    for a, mine in every.items():
        print(f"| {NAMES[a]} | " + " | ".join(f"${mean(p['usd'] for p in mine if p['place'] == str(n)):.2f}" for n in range(1, 7)) + " |")
    print("\n| Setting | On Opus at `xhigh` | On Opus at `medium` | On Sonnet at `medium` |\n| :- | -: | -: | -: |")
    for a, mine in every.items():
        print(f"| {NAMES[a]} | " + " | ".join(str(sum(p["ran_on"] == on for p in mine)) for on in ("opus-xhigh", "opus-medium", "sonnet-medium")) + " |")


def of_quality(rows: list) -> None:
    by = {a: [r for r in rows if r["arm"] == a] for a in ("today", "effort", "routing")}
    tasks, base = sorted({r["task"] for r in rows}), cost(by["today"])
    print("\n## quality")
    for title, field in (("either reading", "solved_either"), ("as the checks were", "solved")):
        share = lambda t, a: mean(r[field] == "1" for r in by[a] if r["task"] == t)  # noqa: E731
        print(f"\n### {title}\n\n| Setting | Solved | In 100 runs, against `off` | A task, against `off` | Middle time | Verdict |\n| :- | -: | :- | :- | -: | :- |")
        for a, mine in by.items():
            less = spread([100 * (share(t, a) - share(t, "today")) for t in tasks], .95) if a != "today" else None
            verdict = "-" if not less else "Suffers" if less[2] < 0 else "**Holds**" if less[1] > -20 and less[0] > -7 else "Undecided"
            print(f"| {NAMES[a]} | {solved(mine, field)} of {len(mine)} | {f'{less[0]:+.1f} ({less[1]:+.1f} to {less[2]:+.1f})' if less else '-'} | {said(times(cost(mine), base)) if less else '-'} | {minutes(mine)} | {verdict} |")
    share = lambda t, a: 1 if t == ARGUED else mean(r["solved_either"] == "1" for r in by[a] if r["task"] == t)  # noqa: E731
    less = spread([100 * (share(t, "routing") - share(t, "today")) for t in tasks], .95)
    print(f"\nWith `{ARGUED}` taken as solved in every run, `always` solves {sum(r['solved_either'] == '1' or r['task'] == ARGUED for r in by['routing'])} of {len(by['routing'])}: {less[0]:+.1f} in 100 ({less[1]:+.1f} to {less[2]:+.1f})")
    print("\n| Task, 8 runs each | `off` | `prompt_effort: on` | `session_routing: always` |\n| :- | -: | -: | -: |")
    for t in tasks:
        two = lambda a: (solved([r for r in by[a] if r["task"] == t]), solved([r for r in by[a] if r["task"] == t], "solved_either"))  # noqa: E731
        print(f"| `{t}` | " + " | ".join(str(x) if x == y else f"{y} (check: {x})" for x, y in map(two, by)) + " |")


def of_agents(rows: list) -> None:
    tasks, code = sorted({r["task"] for r in rows}), {"cachefix-stale-across-services", "deadlock-three-modules", "httpkit-v2-six-services", "migrate-ledger-v3", "migrate-logging-six-packages", "wallet-race-in-payments"}
    mine = lambda some, *words: [r for r in rows if r["task"] in some and any(w in r["arm"].split("-") for w in words)]  # noqa: E731
    print("\n## agents\n\n| Setting | Value | Solved | A run | Against the default | Verdict |\n| :- | :- | -: | -: | :- | :- |")
    high = mine(tasks, "high")
    for value in ("high", "medium", "session"):
        some = mine(tasks, value)
        x = times(cost(some), cost(high), .975) if value != "high" else None
        more = solved(some) - solved(high)
        verdict = "The default" if not x else "Better" if x[2] < 1 and more >= -1 or more >= 4 and all(solved([r for r in some if r["kind"] == k]) >= solved([r for r in high if r["kind"] == k]) for k in {r["kind"] for r in high}) else "Worse" if more <= -3 or x[0] >= 1 and more < 4 else "Undecided"
        print(f"| `agent_effort` | `{value}` | {solved(some)} of {len(some)} | ${mean(r['usd'] for r in some):.2f} | {said(x) if x else '-'} | {verdict} |")
    on, off = mine(code, "gate"), mine(code, "nogate")
    for value, some in (("true", on), ("false", off)):
        x = times(cost(some), cost(on)) if value == "false" else None
        print(f"| `verify_gate` | `{value}` | {solved(some)} of {len(some)} | ${mean(r['usd'] for r in some):.2f} | {said(x) if x else '-'} | {'The default' if not x else 'Better' if x[2] < 1 and solved(some) >= solved(on) - 1 else 'No gain'} |")


def main() -> None:
    runs, prompts = table("runs.csv"), table("prompts.csv")
    counts, aside = [r for r in runs if not r["aside"]], [r for r in runs if r["aside"]]
    part = lambda name: [r for r in counts if r["part"] == name]  # noqa: E731
    if sys.argv[1:] == ["json"]:
        costs = lambda name, arm: cost([r for r in part(name) if r["arm"] == arm])  # noqa: E731
        quoted = {"talk": ("conversations", "effort", 1 - .05 / 3), "talk_always": ("conversations", "routing", 1 - .05 / 3), "task": ("tasks", "effort", .975), "medium": ("tasks", "plain-medium", .95), "over_medium": ("tasks", "effort", .95, "plain-medium")}
        print(json.dumps({name: dict(zip(("ratio", "low", "high"), (round(x, 6) for x in times(costs(where, arm), costs(where, *(base or ["today"])), share)))) for name, (where, arm, share, *base) in quoted.items()}))
        return
    of_tasks(part("tasks"))
    of_conversations(part("conversations"), prompts)
    of_quality(part("quality"))
    of_agents(part("agents"))
    lowered = [(r["task"], r["solved_either"]) for r in counts if r["arm"] == "effort" and r["ran_on"] == "opus-medium"] + [(p["task"], p["solved"]) for p in prompts if p["arm"] == "effort" and p["ran_on"] == "opus-medium"]
    print(f"\nOf {len(lowered)} prompts, from {len({task for task, _ in lowered})} tasks, that `prompt_effort` alone lowered, {[ok for _, ok in lowered].count('0')} left a real mistake")
    print(f"\n## sums\n\nThe {len(counts)} runs that count cost ${sum(r['usd'] for r in counts):.0f} at list price")
    print(f"{len(aside)} runs were set aside, for ${sum(r['usd'] for r in aside):.2f}: " + ", ".join(f"`{r['task']}` {r['arm']}" for r in aside))


if __name__ == "__main__":
    main()
