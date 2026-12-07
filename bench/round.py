"""Read one round's rows and compare each candidate arm with the control arm.

Example:
  python3 bench/round.py ~/.config/model-router-bench/results/rounds/<round>.jsonl --control plugin-plain
"""
from __future__ import annotations

import argparse
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

import rowfile
import run

ALPHA = 0.05
COST_GAP = 0.15  # cost per solved task must be this share lower, or the control's this share lower than the arm's


def load(paths: list[Path]) -> list[dict]:
    """Every row of each file."""
    return [row for path in paths for row in rowfile.read(path, check_schema=False)]


def usable(rows: list[dict], tasks: list[dict] | None = None) -> list[dict]:
    """The rows without a run on an earlier revision of its task, which analyze leaves out too, and without a run whose
    check broke or that the bench itself stopped before the check finished: no verdict on the task was reached."""
    return rowfile.split(rows, run.load_tasks() if tasks is None else tasks)[0]


def arms(rows: list[dict]) -> dict[str, dict]:
    """Per arm: runs, solved, stopped (timeout or budget), cost, cost per solved (None with nothing solved) and the
    median wall time in seconds."""
    out = {}
    for name in sorted({r["config"] for r in rows}):
        mine = [r for r in rows if r["config"] == name]
        solved = sum(bool(r.get("passed")) for r in mine)
        cost = sum(r.get("total_cost_usd") or 0 for r in mine)
        out[name] = {"runs": len(mine), "solved": solved, "stopped": sum(bool(r.get("stopped_by")) for r in mine),
                     "cost": cost, "per_solved": cost / solved if solved else None,
                     "median_wall": statistics.median(r["wall_ms"] for r in mine) / 1000}
    return out


def fisher(solved: int, runs: int, other_solved: int, other_runs: int) -> tuple[float, float]:
    """Exact one-sided Fisher p-values for `solved` of `runs` against `other_solved` of `other_runs`: that the first
    arm's solved share is higher, and that it is lower."""
    total, wins = runs + other_runs, solved + other_solved
    ways = math.comb(total, runs)

    def chance(k: int) -> float:
        return math.comb(wins, k) * math.comb(total - wins, runs - k) / ways
    return sum(chance(k) for k in range(solved, runs + 1)), sum(chance(k) for k in range(solved + 1))


def mann_whitney_lower(values: list[float], other: list[float]) -> float:
    """One-sided p that `values` run lower than `other`: the normal approximation with a tie correction and a
    continuity correction of one half."""
    n, m = len(values), len(other)
    if not n or not m:
        return 1.0
    u = sum((v < o) + 0.5 * (v == o) for v in values for o in other)
    pooled = values + other
    ties = sum(pooled.count(t) ** 3 - pooled.count(t) for t in set(pooled))
    variance = n * m / 12 * ((n + m + 1) - ties / ((n + m) * (n + m - 1)))
    if variance == 0:
        return 1.0
    z = (u - n * m / 2 - 0.5) / math.sqrt(variance)
    return 0.5 * math.erfc(z / math.sqrt(2))


def cost_ratios(rows: list[dict], name: str, control: str) -> list[float]:
    """Each run's cost over the median cost of the control's runs of the same task, leaving out a task with no control
        run or a control median of nothing."""
    median = {}
    for task in {r["task"] for r in rows if r["config"] == control}:
        median[task] = statistics.median(r.get("total_cost_usd") or 0 for r in rows
                                         if r["config"] == control and r["task"] == task)
    return [(r.get("total_cost_usd") or 0) / median[r["task"]] for r in rows
            if r["config"] == name and median.get(r["task"])]


def shared(rows: list[dict], name: str, control: str) -> list[dict]:
    """The rows of the two arms on the tasks both ran."""
    both = {r["task"] for r in rows if r["config"] == name} & {r["task"] for r in rows if r["config"] == control}
    return [r for r in rows if r["config"] in (name, control) and r["task"] in both]


def task_counts(rows: list[dict], name: str, control: str) -> tuple[int, int, int]:
    """On how many tasks `name`'s pass rate is higher than, lower than and the same as `control`'s."""
    higher = lower = same = 0
    for task in {r["task"] for r in rows}:
        rate = [sum(bool(r.get("passed")) for r in rows if r["config"] == c and r["task"] == task)
                / sum(r["config"] == c and r["task"] == task for r in rows) for c in (name, control)]
        higher, lower, same = higher + (rate[0] > rate[1]), lower + (rate[0] < rate[1]), same + (rate[0] == rate[1])
    return higher, lower, same


def compare(rows: list[dict], name: str, control: str) -> dict | None:
    """`name` against `control` on the tasks both ran (None when there are none), as a pass-rate verdict and a cost
        verdict with the figures behind them; no cost verdict when the runs paid with more than one credential."""
    rows = shared(rows, name, control)
    if not rows:
        return None
    table = arms(rows)
    a, b = table[name], table[control]
    gain, loss = fisher(a["solved"], a["runs"], b["solved"], b["runs"])
    tasks = task_counts(rows, name, control)
    pass_rate = ("loss shown" if loss < ALPHA and tasks[1] else "gain shown" if gain < ALPHA and tasks[0]
                 else "no difference shown")
    cost, paid = None, rowfile.credentials(rows)
    if len(paid) < 2 and a["per_solved"] is not None and b["per_solved"] is not None:
        mine, theirs = cost_ratios(rows, name, control), cost_ratios(rows, control, control)
        p_lower, p_higher = mann_whitney_lower(mine, theirs), mann_whitney_lower(theirs, mine)
        x, y = a["per_solved"], b["per_solved"]
        verdict = ("lower shown" if x < y and x <= (1 - COST_GAP) * y and p_lower < ALPHA
                   else "higher shown" if x > y and y <= (1 - COST_GAP) * x and p_higher < ALPHA
                   else "no difference shown")
        cost = {"change": x / y - 1 if y else None, "run_change": statistics.median(mine) - 1 if mine else None,
                "p_lower": p_lower, "p_higher": p_higher, "verdict": verdict}
    return {"arm": name, "p_higher": gain, "p_lower": loss, "pass_rate": pass_rate, "cost": cost, "tasks": tasks,
            "credentials": paid}


def notes(every: list[dict], kept: list[dict], table: dict[str, dict], tasks: list[dict]) -> list[str]:
    """One line for each fact that makes the rows hard to compare: more than one batch, Claude Code version or
    dirty tree among them, arms that ran different tasks or different numbers of runs, and rows left out."""
    lines = []
    for field, what in (("batch", "batches"), ("claude_version", "Claude Code versions")):
        found = sorted({str(r.get(field)) for r in kept})
        if len(found) > 1:
            lines.append(f"note: the rows come from {len(found)} {what}: {', '.join(found)}")
    ran = {name: {r["task"] for r in kept if r["config"] == name} for name in table}
    every_task = set().union(*ran.values())
    lacking = [f"{name} lacks {', '.join(sorted(every_task - mine))}" for name, mine in ran.items() if every_task - mine]
    if lacking:
        lines.append("note: the arms did not run the same tasks: " + "; ".join(lacking)
                     + " (each comparison uses only the tasks both arms ran)")
    dirty = sum(bool(r.get("bench_dirty")) for r in kept)
    if dirty:
        lines.append(f"note: {dirty} of {len(kept)} rows ran from a tree with uncommitted changes (`bench_dirty`)")
    if len({a["runs"] for a in table.values()}) > 1:
        lines.append("note: the arms have different numbers of runs: "
                     + ", ".join(f"{name} {a['runs']}" for name, a in table.items()))
    if len(every) > len(kept):
        _, stale, aside = rowfile.split(every, tasks)
        broken = sum((r.get("grade") or {}).get("verdict") == "broken" for r in aside)
        earlier = f"{len(stale)} on an earlier revision of their task, " if stale else ""
        out = len(every) - len(kept)
        lost = Counter(r["config"] for r in stale + aside)
        lines.append(f"note: {out} row{'s' * (out != 1)} left out: {earlier}{broken} whose check broke, "
                     f"{len(aside) - broken} that the bench stopped before the check finished; by arm, "
                     + ", ".join(f"{name} {n}" for name, n in sorted(lost.items())))
    return lines


def per_task(rows: list[dict], table: dict[str, dict]) -> list[str]:
    """A line for each task: each arm's solved runs of its runs and its cost per solved task."""
    lines = []
    for task in sorted({r["task"] for r in rows}):
        cells = []
        for name in table:
            mine = [r for r in rows if r["config"] == name and r["task"] == task]
            solved = sum(bool(r.get("passed")) for r in mine)
            cost = sum(r.get("total_cost_usd") or 0 for r in mine)
            cells.append(f"{name} {solved}/{len(mine)} " + (f"${cost / solved:.4f}" if solved else "n/a"))
        lines.append(f"  {task}: " + ", ".join(cells))
    return lines


def report(every: list[dict], control: str, tasks: list[dict] | None = None) -> str:
    tasks = run.load_tasks() if tasks is None else tasks
    rows = usable(every, tasks)
    table = arms(rows)
    if control not in table:
        raise ValueError(f"no rows for the control `{control}`; the arms are {', '.join(table)}")
    lines = [f"{'arm':28} {'runs':>4} {'solved':>6} {'stopped':>7} {'cost':>9} {'per solved':>10} {'median wall':>11}"]
    for name, a in table.items():
        per = f"${a['per_solved']:.4f}" if a["per_solved"] is not None else "n/a"
        lines.append(f"{name:28} {a['runs']:>4} {a['solved']:>6} {a['stopped']:>7} {'$%.4f' % a['cost']:>9} {per:>10} "
                     f"{a['median_wall']:>10.0f}s")
    lines += notes(every, rows, table, tasks)
    for name in table:
        common = {r["task"] for r in shared(rows, name, control)}
        uneven = sorted(t for t in common if len({sum(r["config"] == c and r["task"] == t for r in rows)
                                                  for c in (name, control)}) > 1)
        if name != control and len(common) > 1 and uneven:
            lines.append(f"note: {name} and {control} ran different numbers of runs on {', '.join(uneven)}, so the pooled "
                         f"figures weight {'it' if len(uneven) == 1 else 'them'} unequally")
    verdicts = 2 * sum(bool(shared(rows, name, control)) for name in table if name != control)
    if verdicts > 10:
        lines.append(f"note: this round prints {verdicts} verdicts; at {ALPHA} in each of 2 directions, chance alone gives "
                     f"at most about {verdicts * 2 * ALPHA:.1f} of them as shown")
    for name in table:
        if name == control:
            continue
        found = compare(rows, name, control)
        if found is None:
            lines += ["", f"{name} against {control}", "  cannot be compared: the arms ran no task in common"]
            continue
        both = arms(shared(rows, name, control))
        a, b = both[name], both[control]
        cost, (higher, lower, same) = found["cost"], found["tasks"]
        lines += ["", f"{name} against {control}",
                  f"  pass rate: {found['pass_rate']} - solved {a['solved']} of {a['runs']} against {b['solved']} of "
                  f"{b['runs']}, one-sided Fisher p {found['p_higher']:.3f} for higher, {found['p_lower']:.3f} for lower; "
                  f"by task, higher {higher}, lower {lower}, same {same}"]
        if len(found["credentials"]) > 1:
            lines.append(f"  cost: no verdict - the runs paid with {len(found['credentials'])} credentials (`auth`): "
                         + ", ".join(f"`{c}`" for c in found["credentials"]) + "; they price cache writes differently")
        elif cost:
            change, per_run = (f"{c:+.1%}" if c is not None else "n/a" for c in (cost["change"], cost["run_change"]))
            lines.append(f"  cost: {cost['verdict']} - per solved task {change}, per run {per_run} (median), one-sided "
                         f"Mann-Whitney on per-run cost p {cost['p_lower']:.3f} for lower, {cost['p_higher']:.3f} for higher")
        else:
            lines.append("  cost: no difference shown - per solved task is n/a, an arm solved nothing")
    return "\n".join([*lines, "", "per task, solved of runs and cost per solved task", *per_task(rows, table)])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("rows", nargs="+", type=Path, help="the round's result files, one JSON row per line")
    parser.add_argument("--control", required=True, help="the arm every other arm is compared with")
    args = parser.parse_args(argv)
    try:
        print(report(load(args.rows), args.control))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
