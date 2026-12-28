"""Turn bench results into docs/BENCHMARKS.md: pass rate (exact 95% binomial interval) and cost per solved task
(95% bootstrap interval) for each task class and configuration, and one verdict per baseline from paired per-task
differences, withheld when the runs can't support one.

  python3 bench/analyze.py "bench/results/*.jsonl" "bench/results/limited/*.jsonl" --out docs/BENCHMARKS.md
  python3 bench/analyze.py "bench/results/*.jsonl" "bench/results/limited/*.jsonl" --out docs/BENCHMARKS.md --check
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import random
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Callable, NamedTuple, Optional
from fractions import Fraction
from functools import lru_cache
from itertools import accumulate
from pathlib import Path

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
import rowfile  # noqa: E402
import run  # noqa: E402
sys.path.insert(0, str(BENCH.parent / "tools"))
from docs_pages import HEAD_END, HEAD_START  # noqa: E402
from overhead import percentile  # noqa: E402

MIN_RUNS = 10  # fewer runs of either of the split pair than this and a class isn't read as saturated
ALPHA = 0.05  # the 95% intervals, and the one-sided level of the exact comparisons
MARGIN = 0.10  # the non-inferiority margin on pass rate, fixed before any judged run
MARGIN_TEXT = f"{MARGIN * 100:.0f} points"  # a difference of pass rates, never a share of one
DENIAL_SHARE = 0.25  # a cell with more of its runs denied a Bash call than this gets no verdict
DRAWS = 2000  # bootstrap resamples for every cost and time interval the page prints
# The looks, by runs of each task under each arm: the z a WIN needs there.
LOOKS = {4: 2.9, 6: 2.5, 8: 2.2, 10: 2.0}
FUTILITY = -0.07  # a pass-rate gap below this at a look before the last stops the study with no WIN
LOSE_Z = 2.5  # the z a pass-rate LOSE needs at the looks before the last; the last uses the 95% level
LAST_LOSE_Z = 1.96
# How many of 2,000 made-up studies end in each verdict, by bench/simulate.py: run it again after a change to the rule.
SIMULATED = {"equal": {"WIN": 0.0255, "LOSE": 0.0745}, "same bill": {"WIN": 0.069, "LOSE": 0.0755},
             "worse": {"WIN": 0.0045, "LOSE": 0.911}, "cheaper": {"WIN": 0.8815, "LOSE": 0.072},
             "class": {"WIN": 0.02, "LOSE": 0.044}}
LABELS = {"WIN": "WIN", "LOSE": "LOSE", "NONE": "no difference shown", "REFUSED": "no verdict"}
SPLIT_STRONG, SPLIT_WEAK = "defaults", "haiku-medium"  # the pair a task must split to count as telling models apart
BASES = {"delegate": SPLIT_STRONG, "plain": "defaults-plain"}  # Claude Code without the plugin, by the `prompt` its runs got
FORCED = {SPLIT_WEAK: "every subagent on Haiku", "sonnet-medium": "every subagent on Sonnet"}
LEVELS = ("lookup", "standard", "complex", "hardest", "frontier")  # the router's, weakest first (config/models.json)
ALL = "all tasks"  # the row whose verdicts pair every task in a table, whatever its class


def _interval(draws: list[float]) -> tuple[float, float]:
    ordered = sorted(draws)
    return ordered[int(0.025 * (len(ordered) - 1))], ordered[int(0.975 * (len(ordered) - 1))]


def _finite(value: float) -> float | None:
    return None if math.isinf(value) else value


def _betacf(a: float, b: float, x: float) -> float:
    """The continued fraction of the regularized incomplete beta function (modified Lentz)."""
    tiny = 1e-300
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        for aa in (m * (b - m) * x / ((a - 1 + 2 * m) * (a + 2 * m)),
                   -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 1 + 2 * m))):
            d = 1 + aa * d
            d = d if abs(d) > tiny else tiny
            c = 1 + aa / c
            c = c if abs(c) > tiny else tiny
            d = 1 / d
            delta = d * c
            h *= delta
        if abs(delta - 1) < 1e-14:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0 or x >= 1:
        return 0.0 if x <= 0 else 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def t_quantile(p: float, df: int) -> float:
    """The quantile of Student's t at `p` (above 0.5) with `df` degrees of freedom, by bisection on the upper tail."""
    tail = 1 - p
    low, high = 0.0, 1.0
    while 0.5 * _betainc(df / 2, 0.5, df / (df + high * high)) > tail and high < 1e12:
        high *= 2
    for _ in range(200):
        mid = (low + high) / 2
        if 0.5 * _betainc(df / 2, 0.5, df / (df + mid * mid)) > tail:
            low = mid
        else:
            high = mid
    return (low + high) / 2


@lru_cache(maxsize=None)
def _t_bound(z: float, df: int) -> float:
    """The t quantile with `df` degrees of freedom that has the one-sided tail the normal quantile `z` has."""
    return t_quantile(1 - 0.5 * math.erfc(z / math.sqrt(2)), df)


def _head(k: int, n: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p)."""
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def exact_interval(solved: int, n: int) -> tuple[float, float]:
    """The exact (Clopper-Pearson) 95% interval for a pass rate, by bisection on the binomial tail."""
    def bound(above: bool, k: int) -> float:
        low, high = 0.0, 1.0
        for _ in range(60):
            mid = (low + high) / 2
            tail = 1 - _head(k - 1, n, mid) if above else _head(k, n, mid)
            if (tail < ALPHA / 2) == above:
                low = mid
            else:
                high = mid
        return (low + high) / 2
    return (bound(True, solved) if solved else 0.0, bound(False, solved) if solved < n else 1.0)


def _lower_p(k1: int, n1: int, k2: int, n2: int) -> float:
    """Exact one-sided p that the first rate is below the second if both come from one rate (hypergeometric)."""
    total = k1 + k2
    return sum(math.comb(n1, i) * math.comb(n2, total - i) for i in range(max(0, total - n2), k1 + 1)) \
        / math.comb(n1 + n2, total)


def recall(runs: list[dict]) -> Optional[dict]:
    """Mean recall over the runs whose check counted items (`grade.score`): the mean of found over of, the mean items
    found, items there are and stray findings; None when no run has a score."""
    scores = [r["grade"]["score"] for r in runs if isinstance((r.get("grade") or {}).get("score"), dict)
              and r["grade"]["score"].get("of")]
    if not scores:
        return None
    n = len(scores)
    return {"runs": n, "mean": sum(x["found"] / x["of"] for x in scores) / n, "found": sum(x["found"] for x in scores) / n,
            "of": sum(x["of"] for x in scores) / n, "stray": sum(x.get("stray", 0) for x in scores) / n}


def _cell(runs: list[dict], rng: random.Random, draws: int) -> dict:
    """A cell's pass rate with its exact interval and its cost per solved task with a run-level bootstrap interval, for
        display only; verdicts come from `_paired`."""
    costs = [float(r["total_cost_usd"]) for r in runs]
    passed = [bool(r["passed"]) for r in runs]
    n, solved, total = len(runs), sum(passed), sum(costs)
    cps = []
    for _ in range(draws):
        picks = [int(rng.random() * n) for _ in range(n)]
        hits = sum(passed[i] for i in picks)
        cps.append(sum(costs[i] for i in picks) / hits if hits else math.inf)
    return {"runs": n, "solved": solved, "cost_usd": total, "pass_rate": solved / n, "recall": recall(runs),
            "cost_per_solved": total / solved if solved else None,
            "pass_ci": exact_interval(solved, n), "cps_ci": tuple(_finite(v) for v in _interval(cps))}


def _cost_per_solved(runs: list[dict]) -> float:
    solved = sum(bool(r["passed"]) for r in runs)
    return sum(float(r["total_cost_usd"]) for r in runs) / solved if solved else math.inf


STOPS = {"budget": "by the budget cap", "timeout": "by the timeout"}


def _stops(runs: list[dict]) -> str:
    """How many of `runs` the harness stopped, by what."""
    counts = Counter(r["stopped_by"] for r in runs if r.get("stopped_by"))
    return ", ".join(f"{n} {STOPS.get(how, f'by {how}')}" for how, n in sorted(counts.items())) or "none"


def bash_denials(runs: list[dict]) -> tuple[int, int]:
    """How many runs had a Bash call denied, of how many."""
    denied = sum(any(d.get("tool") == "Bash" for d in r.get("permission_denials") or []) for r in runs)
    return denied, len(runs)


class Paired(NamedTuple):
    """What the router's runs and a baseline's give, paired by task."""
    pass_ci: Optional[tuple]  # 95% interval of the pass-rate gap, centred on `gap`; None with one task
    cost_ci: tuple  # 95% interval of the cost-per-solved gap, shown but never tested
    gap: float  # the mean of the per-task pass-rate differences, router minus baseline, as observed
    sd: float  # the resample's standard deviation of that mean
    cost: Optional[tuple]  # what `cost_test` gives, None with fewer than 2 tasks
    runs: int  # the fewest runs of any task on either side
    bill: Optional[float] = None  # the tasks' mean costs a run summed, over the baseline's


def look(runs: int) -> Optional[tuple[int, float]]:
    """The last look reached at `runs` runs of each task per arm and the z it needs for a WIN, None before the first.
    Counts between two looks keep the earlier look's z, which is the stricter one."""
    reached = [n for n in LOOKS if n <= runs]
    return (max(reached), LOOKS[max(reached)]) if reached else None


def _blind(ours: list[dict], theirs: list[dict]) -> str | None:
    """What this many tasks and runs can't show at the look reached though both sides solve every run, as the page says it:
    a WIN or a cost LOSE, whose bounds on the pass rate then still miss the margin whatever the costs are."""
    tasks = {r["task"] for r in ours}
    at = look(min(n for side in (ours, theirs) for n in Counter(r["task"] for r in side).values()))
    if not at:
        return None
    n, z = at
    sd = pass_gap([(n, n, n, n)] * len(tasks))[1]
    missed = [name for name, bound in (("a WIN", z), ("a cost LOSE", LAST_LOSE_Z if n >= max(LOOKS) else LOSE_Z)) if bound * sd >= MARGIN]
    return (f"At {n} runs of each of {len(tasks)} tasks this round can't show {' or '.join(missed)} where both sides solve "
            "everything, so \"no difference shown\" says little here.") if missed else None


def _means(runs: list[dict], value: Callable[[dict], float]) -> dict[str, float]:
    """Each task's mean `value` a run, so that a task which one side ran more often weighs no more there."""
    by: dict[str, list[float]] = {}
    for r in runs:
        by.setdefault(r["task"], []).append(value(r))
    return {task: sum(values) / len(values) for task, values in by.items()}


def _task_costs(ours: list[dict], theirs: list[dict]) -> list[tuple[float, float]]:
    """Per task, the router's mean cost of a run and the baseline's."""
    mine, yours = (_means(side, lambda r: float(r["total_cost_usd"])) for side in (ours, theirs))
    return [(mine[t], yours[t]) for t in sorted(mine)]


def cost_test(costs: list[tuple[float, float]]) -> Optional[tuple[tuple[float, float, int], ...]]:
    """Two paired tests on the per-task mean costs of a run (`_task_costs`): on their log ratios, where every task weighs the
    same, and on their differences in dollars, where a dear task weighs more. A saving on small tasks alone moves the first
    while the bill grows. Each is its mean, its standard error (the sample standard deviation over the square root of the
    task count) and the degrees of freedom (tasks less one), for a t bound; None with fewer than 2 tasks that cost both
    sides something."""
    logs = [math.log(a / b) for a, b in costs if a > 0 and b > 0]
    if len(logs) < 2:
        return None

    def test(values: list[float]) -> tuple[float, float, int]:
        n, mean = len(values), sum(values) / len(values)
        return mean, math.sqrt(sum((x - mean) ** 2 for x in values) / (n - 1) / n), n - 1
    return test(logs), test([a - b for a, b in costs])


def _convolve(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b, i):
                out[j] += x * y
    return out


def pass_gap(counts: list[tuple[int, int, int, int]]) -> tuple[float, float, Optional[tuple[float, float]]]:
    """The router's pass rate minus a baseline's over tasks, each task given as the router's solved runs and runs, then
    the baseline's: the observed mean of the per-task gaps, its standard deviation and its 95% interval. Both come from
    the resample that draws the tasks and then each drawn task's runs, with replacement, worked out exactly instead of
    drawn, so equal results always read the same. Each task's runs get one solved and one failed run added, so a cell
    where every run passed still has spread (Agresti-Caffo), and the result is moved to the observed mean, which the
    added runs would otherwise pull toward zero. One task can't show how tasks differ, so it gets no interval."""
    k = len(counts)
    seen = float(sum(Fraction(a, n) - Fraction(b, m) for a, n, b, m in counts) / k)
    grid = math.lcm(*(n + 2 for c in counts for n in (c[1], c[3])))
    one = [0.0] * (2 * grid + 1)  # the chance of each gap of one drawn task, from -1 to 1 in steps of 1/grid
    for a, n, b, m in counts:
        ours, theirs = ([math.comb(r + 2, i) * q ** i * (1 - q) ** (r + 2 - i) for i in range(r + 3)]
                        for r, q in ((n, (a + 1) / (n + 2)), (m, (b + 1) / (m + 2))))
        for i, x in enumerate(ours):
            for j, y in enumerate(theirs):
                one[grid + i * grid // (n + 2) - j * grid // (m + 2)] += x * y / k
    mean = sum(p * (i / grid - 1) for i, p in enumerate(one))
    sd = math.sqrt(sum(p * (i / grid - 1 - mean) ** 2 for i, p in enumerate(one)) / k)
    if k == 1:
        return seen, sd, None
    every, power, left = [1.0], one, k  # the chance of each sum of k drawn tasks' gaps
    while left:
        if left & 1:
            every = _convolve(every, power)
        left >>= 1
        if left:
            power = _convolve(power, power)

    def cut(chances: list[float]) -> int:
        return next(i for i, total in enumerate(accumulate(chances)) if total >= ALPHA / 2)
    # Rounded so a bound on the margin itself can't land either side of it by float error.
    low, high = (round(i / (k * grid) - 1 - mean + seen, 12) for i in (cut(every), len(every) - 1 - cut(every[::-1])))
    return seen, sd, (low, high)


def _paired(ours: list[dict], theirs: list[dict], rng: random.Random, draws: int) -> Paired:
    """The router's pass rate and cost per solved task minus a baseline's, paired by task: the first from `pass_gap`,
    the second from `draws` resamples of the tasks and then of each drawn task's runs."""
    tasks = sorted({r["task"] for r in ours})
    cells = [[([float(r["total_cost_usd"]) for r in side if r["task"] == t], [bool(r["passed"]) for r in side if r["task"] == t])
              for side in (ours, theirs)] for t in tasks]
    seen, sd, pass_ci = pass_gap([(sum(a[1]), len(a[1]), sum(b[1]), len(b[1])) for a, b in cells])
    rand, k = rng.random, len(tasks)
    costs = []
    for _ in range(draws):
        sums = [0.0, 0, 0.0, 0]
        for _ in range(k):
            for side, (cost, passed) in enumerate(cells[int(rand() * k)]):
                n = len(cost)
                for _ in range(n):
                    i = int(rand() * n)
                    sums[2 * side] += cost[i]
                    sums[2 * side + 1] += passed[i]
        a = sums[0] / sums[1] if sums[1] else math.inf
        b = sums[2] / sums[3] if sums[3] else math.inf
        costs.append(math.nan if math.isinf(a) and math.isinf(b) else a - b)
    runs = min(len(c[1]) for pair in cells for c in pair)
    means = _task_costs(ours, theirs)
    mine, yours = (sum(side) for side in zip(*means))
    return Paired(pass_ci, _cost_interval(costs), seen, sd, cost_test(means), runs, mine / yours if yours else None)


def _cost_interval(draws: list[float]) -> tuple[float, float]:
    """The interval of cost differences; a draw where neither side solved a run has no difference, so it counts as
    unbounded on both sides and can only make a bound n/a."""
    known = [d for d in draws if not math.isnan(d)]
    unknown = len(draws) - len(known)
    return _interval(known + [-math.inf] * unknown)[0], _interval(known + [math.inf] * unknown)[1]


def _refusal(name: str, ours: list[dict], base: str, theirs: list[dict]) -> str | None:
    """Why the router's runs and a baseline's can't support a verdict, if they can't."""
    why = []
    # Each side's cost is pooled over its runs, so a task one side ran more often weighs more on that side.
    mine, yours = (Counter((r["task"], r["batch"]) for r in side) for side in (ours, theirs))
    uneven = sorted(k for k in mine.keys() | yours.keys() if mine[k] != yours[k])
    if uneven:
        (task, batch), more = uneven[0], len(uneven) - 1
        why.append(f"`{task}` in batch `{batch}` ran {mine[uneven[0]]} times under "
                   f"`{name}` and {yours[uneven[0]]} under `{base}`" + (f", and {more} more task and batch pair(s) "
                                                                        "differ" if more else ""))
    prompts = sorted({r["prompt"] for r in ours + theirs})
    if len(prompts) > 1:
        why.append(f"the runs got {len(prompts)} prompts (`prompt`): {', '.join(prompts)}")
    builds = {r.get("plugin_hash") for r in ours}
    if len(builds) > 1:
        why.append(f"`{name}`'s runs loaded {len(builds)} plugin builds (`plugin_hash`)")
    for who, runs in ((name, ours), (base, theirs)):  # run.py compares these only with the rows of its own --out
        for key, what in (("env_hash", "environments"), ("session_effort", "efforts")):
            had = {r.get(key) for r in runs}
            if len(had) > 1:
                why.append(f"`{who}`'s runs had {len(had)} {what} (`{key}`)")
    paid = rowfile.credentials(ours + theirs)
    if len(paid) > 1:
        why.append(f"the runs paid with {len(paid)} credentials (`auth`): {', '.join(f'`{a}`' for a in paid)}; they "
                   "price cache writes differently")
    versions = sorted({str(r.get("claude_version")) for r in ours + theirs})
    if len(versions) > 1:
        why.append(f"the runs ran on {len(versions)} Claude Code versions (`claude_version`): {', '.join(versions)}")
    # A task may have its own budget or time limit, but both sides must have run it at that one.
    for key, what in (("budget_usd", "budget"), ("timeout", "time limit")):
        for task in sorted({r["task"] for r in ours} & {r["task"] for r in theirs}):
            a, b = (", ".join(sorted({str(r.get(key)) for r in side if r["task"] == task})) for side in (ours, theirs))
            if a != b:
                why.append(f"`{task}` ran at {what} {a} under `{name}` and {b} under `{base}` (`{key}`)")
                break
    dirty = sum(bool(r.get("bench_dirty")) for r in ours + theirs)
    if dirty:
        why.append(f"{dirty} of the runs ran from code with uncommitted changes (`bench_dirty`)")
    for who, runs in ((name, ours), (base, theirs)):
        denied, n = bash_denials(runs)
        if denied > DENIAL_SHARE * n:
            why.append(f"Bash denied in {denied} of {n} `{who}` runs, more than a quarter")
    return "; ".join(why) or None


def _at(p: Paired, solved: tuple) -> tuple[str, str, bool]:
    """The verdict against one baseline at one look, and whether it ends the study (a WIN, a LOSE or a futility stop);
    `solved` is the router's solved runs and runs, then the baseline's, both over the same runs as `p`. Nothing is
    decided before the first look (`LOOKS`). At a look a WIN needs the pass-rate gap's lower bound at that look's z
    within the margin and the upper bounds of both paired cost tests at that z (t bounds, tasks less one degrees of freedom)
    below zero. A LOSE comes at a look too, from the pass-rate bound or the exact pooled test, a screen for harm."""
    seen = (f"cost per solved task {_fmt(p.cost_ci[0])} to {_fmt(p.cost_ci[1])}, "
            + ("pass rate {:+.0f} to {:+.0f} points (95% intervals".format(*(x * 100 for x in p.pass_ci)) if p.pass_ci else
               "no pass-rate interval on one task (95% interval") + " of the router's minus the baseline's)")
    if p.cost:
        seen += f"; cost per run {math.exp(p.cost[0][0]):.2f} times the baseline's as the geometric mean of the tasks' ratios" + (
            f" and {p.bill:.2f} times in all" if p.bill is not None else "")
    at = look(p.runs)
    if not at:
        return "NONE", (f"no look yet: the first is at {min(LOOKS)} runs of each task (this has {p.runs}); {seen}"), False
    n, z = at
    z_lose = LAST_LOSE_Z if n >= max(LOOKS) else LOSE_Z
    lower, upper = p.gap - z * p.sd, p.gap + z_lose * p.sd
    cheaper, dearer = (p.cost is not None and all(side * mean > _t_bound(bound, df) * error for mean, error, df in p.cost)
                       for side, bound in ((-1, z), (1, z_lose)))
    behind = _lower_p(*solved)
    if upper < 0 or behind < ALPHA:
        return "LOSE", (f"pass rate behind beyond noise at look {n}: solved {solved[0]} of {solved[1]} runs against "
                        f"{solved[2]} of {solved[3]} (exact one-sided p = {behind:.3f}); {seen}"), True
    if dearer and upper < MARGIN:
        return "LOSE", (f"dearer per run beyond noise at look {n}, pass rate shown under {MARGIN_TEXT} ahead; "
                        f"{seen}"), True
    if n < max(LOOKS) and p.runs == n and p.gap < FUTILITY:
        return "NONE", (f"futility stop at {n} runs of each task: the pass rate is {_gap(p.gap, FUTILITY)} points "
                        f"behind, past {abs(FUTILITY) * 100:.0f}; {seen}"), True
    if cheaper and lower > -MARGIN:
        return "WIN", (f"cheaper beyond noise at look {n} (z {z}), its pass rate shown no more than {MARGIN_TEXT} "
                       f"behind; {seen}"), True
    # A cost gap that clears noise but not the pass-rate margin stays "no difference shown"; the reason keeps it visible.
    if cheaper:
        return "NONE", (f"cheaper beyond noise, but the pass rate may be {_gap(lower)} points behind (the lower bound "
                        f"at z {z}, which is not the 95% interval below), and a WIN needs it within {MARGIN_TEXT}; "
                        f"{seen}"), False
    if dearer:
        return "NONE", (f"dearer beyond noise, but the pass rate may be {_gap(upper)} points ahead (the upper bound "
                        f"at z {z_lose}), and a LOSE needs it under {MARGIN_TEXT}; {seen}"), False
    return "NONE", seen, False


def _first_runs(rows: list[dict], k: int) -> list[dict]:
    """The first `k` runs of each task, in run order."""
    out: list[dict] = []
    for task in sorted({r["task"] for r in rows}):
        mine = sorted((r for r in rows if r["task"] == task), key=lambda r: (r.get("run") or 0, str(r.get("batch")), str(r.get("started_at"))))
        out += mine[:k]
    return out


def sequential(ours: list[dict], theirs: list[dict], seed: str, draws: int) -> tuple[str, str, Paired]:
    """The verdict against one baseline, read as a group-sequential study: at each look reached, in order, on the first
    `k` runs of each task (`LOOKS`, and nothing past the last), and the first look that ends the study decides.
    Without one, the last look reached gives the reading; before the first, all the runs do."""
    counts = Counter(r["task"] for r in ours)
    reach, most = min(counts.values()), max(counts.values())
    steps = [k for k in LOOKS if k <= reach] or [None]
    for k in steps:
        o, t = (ours, theirs) if k is None else (_first_runs(ours, k), _first_runs(theirs, k))
        paired = _paired(o, t, random.Random(f"{seed}/{k}"), draws)
        solved = tuple(x for side in (o, t) for x in (sum(bool(r["passed"]) for r in side), len(side)))
        code, reason, stop = _at(paired, solved)
        if stop:
            break
    if k is not None and k < most:
        reason += f"; read at look {k}, on the first {k} of {most} runs of each task"
        if not stop and look(most)[0] > k:  # more runs of that task would have brought a further look
            reason += f", since `{min(counts, key=counts.get)}` has {reach}"
    return code, reason, paired


def _gap(share: float, limit: float = MARGIN) -> str:
    """A pass-rate gap in points, with a decimal (rounded up) where whole points would read as the limit itself."""
    points = abs(share) * 100
    return f"{points:.0f}" if f"{points:.0f}" != f"{abs(limit) * 100:.0f}" else f"{math.ceil(points * 10 - 1e-9) / 10:.1f}"


def _fmt(value: float) -> str:
    return "n/a" if math.isinf(value) else f"{'-' if value < 0 else '+'}${abs(value):.4f}"


def _status(verdicts: dict) -> str:
    """A class's status: LOSE when any baseline beats the router, no verdict when a comparison has none, WIN only
    when it wins against every baseline, else no difference shown. A forced-model control (`control` in configs.json)
    is shown for reference and never counts."""
    codes = [v["verdict"] for v in verdicts.values() if not v.get("control")]
    for code in ("LOSE", "REFUSED"):
        if code in codes:
            return code
    return "WIN" if codes and all(c == "WIN" for c in codes) else "NONE" if codes else "REFUSED"


def splitting_tasks(runs: list[dict], weak: str = SPLIT_WEAK) -> list[str] | None:
    """The tasks that tell two models apart, `SPLIT_STRONG` solving at least 2 of every 3 runs and `weak` at most
        1 of 3 (a reading rule, not a significance test); None when either configuration has no runs."""
    def solved(task: str, config: str) -> tuple[int, int]:
        ok = [bool(r["passed"]) for r in runs if r["task"] == task and r["config"] == config]
        return sum(ok), len(ok)
    if not any(r["config"] == SPLIT_STRONG for r in runs) or not any(r["config"] == weak for r in runs):
        return None
    out = []
    for task in sorted({r["task"] for r in runs}):
        (s, sn), (w, wn) = solved(task, SPLIT_STRONG), solved(task, weak)
        if sn and wn and 3 * s >= 2 * sn and 3 * w <= wn:
            out.append(task)
    return out


def _quality(cells: dict, runs: list[dict]) -> dict:
    """Whether a class's tasks tell models apart: when `haiku-medium` can't be told from `defaults` by an exact one-sided
    test, the class is `saturated` and an equal pass rate there says nothing."""
    weak, strong = SPLIT_WEAK, SPLIT_STRONG
    out = {"saturated": None, "splits": {w: tasks for w in FORCED if (tasks := splitting_tasks(runs, w)) is not None}}
    missing = [c for c in (strong, weak) if c not in cells]
    if missing:
        return {**out, "reason": " and ".join(f"`{c}`" for c in missing) + " didn't run, so the class can't show "
                                 "whether the tasks tell models apart"}
    w, s = cells[weak], cells[strong]
    if min(w["runs"], s["runs"]) < MIN_RUNS:
        return {**out, "reason": f"too few runs ({MIN_RUNS} of each needed) to say whether the tasks tell models apart"}
    p = _lower_p(w["solved"], w["runs"], s["solved"], s["runs"])
    seen = (f"`{weak}` solved {w['solved']} of {w['runs']} and `{strong}` {s['solved']} of {s['runs']} (exact "
            f"one-sided p = {p:.3f})")
    if p >= ALPHA:
        return {**out, "saturated": True, "reason": f"{seen}, so `{weak}` wasn't shown to solve fewer and these tasks "
                                                    "didn't tell the agents' models apart"}
    return {**out, "saturated": False, "reason": f"{seen}, so `{weak}` solved fewer and these tasks tell the agents' models apart"}


def _wall(router: str, judged_on: dict[str, tuple]) -> str:
    """The median wall time a run of the router and of each baseline, over the runs it was judged on, and which are faster."""
    # Compared as printed, so two medians that read the same are never called slower.
    pairs = {b: [round(_median([_seconds(r) for r in side])) for side in judged_on[b]] for b in sorted(judged_on)}
    slower = [f"`{b}`" for b, (mine, base) in pairs.items() if mine > base]
    told = [f"{mine} s against {base} s for `{b}`" for b, (mine, base) in pairs.items()]
    return (f"median wall time a run {', '.join(told)}; `{router}` is "
            + (f"slower than {' and '.join(slower)}" if slower else "not slower than any of them")
            + ", and the verdict does not weigh wall time")


def _summary(cls: str, runs: list[dict], *, routers: frozenset[str], router: str, draws: int, seed: int,
             session: str, exclude: frozenset[str] = frozenset(), controls: frozenset[str] = frozenset()) -> dict:
    """One row of a table: each configuration's cell and the router's verdict against each baseline but those in
    `exclude`, and against each forced-model control in `controls`, which is read the same way but never sets the
    status or the rank. On the all-tasks row each baseline is judged on the tasks both it and the router ran."""
    configs = sorted({r["config"] for r in runs}, key=lambda c: (c != router, c))
    by = {c: [r for r in runs if r["config"] == c] for c in configs}
    # One generator per cell and per pair, so draws never depend on which other cells are in the page.
    cells = {c: _cell(by[c], random.Random(f"{seed}/{session}/{cls}/{c}"), draws) for c in configs}
    # A router variant (any configuration that loads the plugin) is a rival build, never a baseline.
    base = [c for c in configs if c != router and c not in routers and c not in exclude]  # controls included, flagged below
    verdicts, judged_on = {}, {}

    def judge(b: str, ours: list[dict], theirs: list[dict]) -> tuple:
        code, reason, paired = sequential(ours, theirs, f"{seed}/{session}/{cls}/{router}/{b}", draws)
        return code, reason, paired.pass_ci, paired.cost_ci

    for b in base if router in cells else []:
        ours, theirs, over = by[router], by[b], ""
        if cls == ALL:
            both = {r["task"] for r in ours} & {r["task"] for r in theirs}
            if not both:
                continue
            ours, theirs = [r for r in ours if r["task"] in both], [r for r in theirs if r["task"] in both]
            over = f"over the {len(both)} task{'s' * (len(both) != 1)} both ran: "
        judged_on[b] = ours, theirs
        why = _refusal(router, ours, b, theirs)
        if why:
            verdicts[b] = {"verdict": "REFUSED", "reason": over + why}
            continue
        code, reason, pass_ci, cost_ci = judge(b, ours, theirs)
        stopped = [r for r in theirs if r.get("stopped_by")]
        # A cap or timeout that stopped the baseline must not hand the router its verdict; a LOSE can't get worse.
        if stopped and code != "LOSE":
            again = judge(b, ours, [dict(r, passed=True) if r.get("stopped_by") else r for r in theirs])[0]
            if again != code:
                verdicts[b] = {"verdict": "REFUSED", "reason": f"{over}{len(stopped)} of `{b}`'s {len(theirs)} runs were "
                               f"stopped by the harness ({_stops(stopped)}); counted as solved, the verdict would be "
                               f"{LABELS[again]}, so the stopped runs decide it"}
                continue
        verdicts[b] = {"verdict": code, "reason": over + reason, "pass_ci": pass_ci,
                       "cost_ci": tuple(map(_finite, cost_ci))}
    for b in verdicts:
        if b in controls:
            verdicts[b]["control"] = True
    status = _status(verdicts)
    # A rank is a cost claim, which a row with no verdict can't support; each baseline counts on its judged runs.
    ranked = [pair for b, pair in judged_on.items() if b not in controls]
    rank = 1 + sum(_cost_per_solved(theirs) < _cost_per_solved(ours) for ours, theirs in ranked) \
        if ranked and status != "REFUSED" else None
    open_ones = [pair for b, pair in judged_on.items() if b not in controls and verdicts[b]["verdict"] == "NONE"]
    return {"class": cls, "configs": cells, "verdicts": verdicts, "status": status, "rank": rank, "among": 1 + len(ranked),
            "blind": next(filter(None, (_blind(*pair) for pair in open_ones)), None) if cls == ALL else None,
            "reason": "no router or baseline runs" if not verdicts else
            f"{_verdict_text(verdicts)}; {_wall(router, judged_on)}",
            "quality": _quality(cells, runs)}


def summarize(rows: list[dict], *, routers: frozenset[str], router: str = "plugin", draws: int = DRAWS,
              seed: int = 0, session: str = "", exclude: frozenset[str] = frozenset(),
              controls: frozenset[str] = frozenset()) -> list[dict]:
    """One row per task class."""
    order = {name: i for i, name in enumerate(run.CLASSES)}
    return [_summary(cls, [r for r in rows if r["class"] == cls], routers=routers, router=router, draws=draws,
                     seed=seed, session=session, exclude=exclude, controls=controls)
            for cls in sorted({r["class"] for r in rows}, key=lambda c: (order.get(c, len(order)), c))]


def overall(rows: list[dict], *, routers: frozenset[str], router: str = "plugin", draws: int = DRAWS,
            seed: int = 0, session: str = "", exclude: frozenset[str] = frozenset(),
            controls: frozenset[str] = frozenset()) -> dict | None:
    """One row over every task in a table, the tasks of all its classes resampled together, so a plan with one task
    per class can still show the margin."""
    return _summary(ALL, rows, routers=routers, router=router, draws=draws, seed=seed,
                    session=session, exclude=exclude, controls=controls) if rows else None


def _verdict_text(verdicts: dict) -> str:
    """The verdicts against each baseline, those that share a verdict and a reason named together."""
    def told(group: dict) -> str:
        groups: dict[tuple, list[str]] = {}
        for b, v in sorted(group.items()):
            groups.setdefault((v["verdict"], v["reason"]), []).append(b)
        return "; ".join(f"{LABELS[code]} against {', '.join(f'`{b}`' for b in names)} ({reason})"
                         for (code, reason), names in groups.items())
    judged = {b: v for b, v in verdicts.items() if not v.get("control")}
    controls = {b: v for b, v in verdicts.items() if v.get("control")}
    return "; ".join(part for part in (told(judged), f"for reference, against forced-model controls, which set no status "
                                                      f"or rank: {told(controls)}" if controls else "") if part)


def _money(value: float | None) -> str:
    return "n/a" if value is None else f"${value:.4f}"


def _cell_text(cell: dict) -> str:
    low, high = cell["pass_ci"]
    cps_low, cps_high = cell["cps_ci"]
    found = cell.get("recall")
    return (f"{cell['solved']} of {cell['runs']} solved ({cell['pass_rate']:.0%}; {low:.0%} to {high:.0%}); "
            f"{_money(cell['cost_per_solved'])} per solved ({_money(cps_low)} to {_money(cps_high)})"
            + (f"; recall {found['mean']:.0%}, {found['found']:.1f} of {found['of']:.1f} items over {found['runs']} "
               f"scored run{'s' * (found['runs'] != 1)}" if found else ""))


def _table(summary: list[dict]) -> list[str]:
    configs = list(dict.fromkeys(c for row in summary for c in row["configs"]))
    lines = ["| Task class | " + " | ".join(configs) + " | Rank | Status |",
             "| :- | " + " | ".join(":-" for _ in configs) + " | -: | :- |"]
    for row in summary:
        cells = [_cell_text(row["configs"][c]) if c in row["configs"] else "not run" for c in configs]
        rank = f"{row['rank']} of {row['among']}" if row["rank"] else "n/a"
        lines.append(f"| {row['class']} | " + " | ".join(cells) + f" | {rank} | {LABELS[row['status']]} |")
    return [*lines, "", *[line for row in summary if row["blind"] for line in (row["blind"], "")],
            *[f"- {row['class']}: {row['reason']}." for row in summary]]


def pairs(configs: list[dict]) -> dict[str, str]:
    """Each judged router's own baseline: the configuration without the plugin that differs from it in nothing else."""
    def rest(c: dict) -> dict:
        return {k: v for k, v in c.items() if k not in ("id", "description", "plugin", "judged", "control", "patch")}
    return {c["id"]: b["id"] for c in configs if c.get("judged")
            for b in configs if not b.get("plugin") and rest(b) == rest(c)}


def sessions(results: Results, router: str | None = None) -> list[tuple]:
    """One summary per session model, since a configuration costs differently on each, with its class rows and its all-
        tasks row; its router is `router`, or else the first configuration configs.json marks `judged` that has rows in
        that session's group. Each other judged router whose own baseline has rows there gets its verdicts too. A
        router is never judged against another judged router's own baseline, unless that baseline is its own too."""
    groups: dict[str, list[dict]] = {}
    for r in results.rows:
        groups.setdefault(r["main_model"], []).append(r)
    judged = [c["id"] for c in results.configs if c.get("judged")]
    patched = {c["id"] for c in results.configs if c.get("patch")}
    own = pairs(results.configs)
    out = []
    for model, group in sorted(groups.items()):
        ran = {r["config"] for r in group}
        # A patched copy is never the page's router by default; it shows under "Verdicts for".
        plain = [c for c in judged if c not in patched]
        chosen = router or next((c for c in plain if c in ran), plain[0] if plain else "plugin")
        extra = [] if router else [c for c in judged if c != chosen and c in ran and own.get(c) in ran]

        def judge(name: str) -> tuple:
            # Two routers can share one baseline, as a router and its patched copy do; each is judged against it.
            kwargs = {"routers": results.routers, "router": name, "session": model, "controls": results.controls,
                      "exclude": frozenset(b for r, b in own.items() if r != name and b != own.get(name))}
            return summarize(group, **kwargs), overall(group, **kwargs)
        out.append((model, chosen, *judge(chosen), group, [(name, *judge(name)) for name in extra]))
    return out


def _quality_lines(summary: list[dict]) -> list[str]:
    lines = ["### Do the tasks tell models apart", ""]
    for row in summary:
        q = row["quality"]
        tag = "saturated" if q["saturated"] else "not saturated" if q["saturated"] is False else "not known"
        split = "; ".join(f"from `{w}`: " + (", ".join(f"`{t}`" for t in tasks) or "none") for w, tasks in q["splits"].items())
        lines.append(f"- {row['class']}: {tag}, {q['reason']}." + (f" Tasks that split `{SPLIT_STRONG}` {split}." if split else ""))
    return lines


def _failed_tasks(rows: list[dict], configs: list[str]) -> list[str]:
    """Each task some configuration failed, with every configuration's solved runs and what they found, since a class or
    the whole round can hide the one task that tells the models apart."""
    def told(task: str, config: str) -> str:
        mine = [r for r in rows if r["task"] == task and r["config"] == config]
        found = recall(mine)
        return (f"{sum(bool(r['passed']) for r in mine)} of {len(mine)}" + (f", {found['found']:.1f} of {found['of']:.0f} items found" if found else "")
                if mine else "not run")
    failed = sorted({r["task"] for r in rows if not r["passed"]})
    if not failed:
        return []
    others = len({r["task"] for r in rows}) - len(failed)
    lines = ["### The tasks some configuration failed", "",
             f"Every configuration solved all its runs of the other {others} task{'s' * (others != 1)}. Items are what the check of a review "
             "counts, on average over the runs." if others else "No task was solved in every run.", "",
             "| Task | " + " | ".join(configs) + " |", "| :- | " + " | ".join(":-" for _ in configs) + " |",
             *[f"| `{t}` | " + " | ".join(told(t, c) for c in configs) + " |" for t in failed], ""]
    for weak, who in FORCED.items():
        for task in splitting_tasks(rows, weak) or []:
            lines += [f"`{task}` hints that the agents' model matters: `{weak}` ({who}) solved {told(task, weak)}, against "
                      f"{told(task, SPLIT_STRONG)} under `{SPLIT_STRONG}` (subagents on the session model). It was picked after "
                      "seeing the data and rests on few runs, so it is no proof.", ""]
    return lines


CACHE_FIELDS = ("cache_read_tokens", "cache_write_tokens", "fresh_input_tokens")


def _cache_told(rows: list[dict]) -> list[dict]:
    """The rows that record all three cache counts; a run with no result line has none, which is never read as zero."""
    return [r for r in rows if all(isinstance(r.get(k), (int, float)) for k in CACHE_FIELDS)]


def _cache_share(rows: list[dict]) -> float | None:
    """Cache reads over all input tokens, which are input plus cache reads plus cache writes, over the rows that record them."""
    told = _cache_told(rows)
    total = sum(r[k] for r in told for k in CACHE_FIELDS)
    return sum(r["cache_read_tokens"] for r in told) / total if total else None


def _metric_text(cell: list[dict], routed: bool) -> str:
    secs = [_seconds(r) for r in cell]
    parts = [f"p50 {_median(secs):.0f} s, p90 {percentile(secs, 0.9):.0f} s"]
    share, told = _cache_share(cell), len(_cache_told(cell))
    parts.append("cache n/a" if share is None else f"cache {share:.0%}"
                 + (f" ({told} of {len(cell)} runs)" if told < len(cell) else ""))
    parts.append("Bash denied in {} of {}".format(*bash_denials(cell)))
    calls = [c for r in cell for c in r["agent_calls"]]
    parts.append(f"model named on {sum(bool(c.get('named_model')) for c in calls)} of {len(calls)} Agent calls and "
                 f"effort on {sum(bool(c.get('named_effort')) for c in calls)}")
    if not routed:
        return ", ".join(parts + ["not routed"])
    known = [r for r in cell if isinstance(r.get("routed"), list)]
    # A run counts toward a level when every one of its spawns got that level.
    first = [(r["routed"][0]["level"], bool(r.get("passed"))) for r in known
             if r["routed"] and r["routed"][0].get("level") and len({s.get("level") for s in r["routed"]}) == 1]
    levels: dict[str, list[int]] = {}
    for level, ok in first:
        levels.setdefault(level, [0, 0])
        levels[level][0] += ok
        levels[level][1] += 1
    if levels:
        order = sorted(levels, key=lambda lv: LEVELS.index(lv) if lv in LEVELS else len(LEVELS))
        text = ", ".join(f"{lv} {levels[lv][0]}/{levels[lv][1]}" for lv in order)
        parts.append(f"accuracy by level: {text} ({len(first)} of {len(cell)} runs; "
                     f"{len(cell) - len(first)} left out for no spawn, spawns at more than one level or no record)"
                     if len(first) < len(cell) else f"accuracy by level: {text}")
    else:
        parts.append("accuracy by level n/a")
    spawns = sum(len(r["routed"]) for r in known)
    parts.append(f"escalated {sum(r['redos'] for r in known)} of {spawns} spawns" if spawns else "escalation n/a")
    return ", ".join(parts)


def _metrics(summary: list[dict], rows: list[dict], routers: frozenset[str]) -> list[str]:
    configs = list(dict.fromkeys(c for row in summary for c in row["configs"]))
    lines = ["### Run metrics", "", "| Task class | " + " | ".join(configs) + " |",
             "| :- | " + " | ".join(":-" for _ in configs) + " |"]
    for row in summary:
        cells = []
        for c in configs:
            cell = [r for r in rows if r["class"] == row["class"] and r["config"] == c]
            cells.append(_metric_text(cell, c in routers) if cell else "not run")
        lines.append(f"| {row['class']} | " + " | ".join(cells) + " |")
    return lines


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def _waited(row: dict) -> float:
    return row.get("wakeup_wait_ms") or 0


def _seconds(row: dict, bare: bool = False) -> float:
    return (row["wall_ms"] - (_waited(row) if bare else 0)) / 1000


def task_ratios(mine: list[dict], theirs: list[dict], bare: bool = False) -> list[float]:
    """For each task both ran, the median wall time in `mine` over the median in `theirs`, with the wakeup waits taken
    out when `bare`."""
    ratios = []
    for task in sorted({r["task"] for r in mine} & {r["task"] for r in theirs}):
        base = _median([_seconds(r, bare) for r in theirs if r["task"] == task])
        if base > 0:
            ratios.append(_median([_seconds(r, bare) for r in mine if r["task"] == task]) / base)
    return ratios


def task_ratio(mine: list[dict], theirs: list[dict], bare: bool = False) -> float | None:
    """The median of `task_ratios`."""
    ratios = task_ratios(mine, theirs, bare)
    return _median(ratios) if ratios else None


def sign_test(slower: int, n: int) -> float:
    """The two-sided exact p of `slower` of `n` tasks slower, where each is as likely as not."""
    tail = sum(math.comb(n, k) for k in range(max(slower, n - slower), n + 1)) / 2 ** n
    return min(1.0, 2 * tail) if n else 1.0


def ratio_interval(mine: list[dict], theirs: list[dict], value: Callable[[dict], float], rng: random.Random,
                   draws: int = DRAWS) -> tuple[float, float] | None:
    """The 95% interval of the tasks' mean `value` a run, such as a cost, summed in `mine` over `theirs`: each draw takes the
    tasks with replacement, then each drawn task's runs in both, as the verdict rule's resample does."""
    tasks = sorted({r["task"] for r in mine} & {r["task"] for r in theirs})
    if not tasks:
        return None
    ours = {t: [value(r) for r in mine if r["task"] == t] for t in tasks}
    base = {t: [value(r) for r in theirs if r["task"] == t] for t in tasks}
    rand, ratios = rng.random, []
    for _ in range(draws):
        a = b = 0.0
        for _ in tasks:
            task = tasks[int(rand() * len(tasks))]
            a += sum(ours[task][int(rand() * len(ours[task]))] for _ in ours[task]) / len(ours[task])
            b += sum(base[task][int(rand() * len(base[task]))] for _ in base[task]) / len(base[task])
        if b > 0:
            ratios.append(a / b)
    return _interval(ratios) if ratios else None


def _against(rows: list[dict], configs: list[str]) -> list[tuple[str, list[str]]]:
    """Each baseline with rows here, and the configurations whose runs got its prompt, itself among them."""
    prompts = {r["config"]: r["prompt"] for r in rows}
    return [(base, [c for c in configs if c == base or BASES.get(prompts.get(c)) == base]) for base in BASES.values() if base in prompts]


def _ratios(rows: list[dict], configs: list[str], base: str) -> list[str]:
    """Each configuration's cost and wall time a run over those of `base`, and whether each is beyond noise."""
    def told(mine: list[dict], theirs: list[dict], value: Callable[[dict], float], seed: str) -> str:
        span = ratio_interval(mine, theirs, value, random.Random(seed))
        ours, base_sum = (sum(_means(side, value).values()) for side in (mine, theirs))
        if span is None or not base_sum:
            return "n/a"
        runs = [Counter(r["task"] for r in side) for side in (mine, theirs)]
        few = len(runs[0]) < 2 or not look(min(min(side.values()) for side in runs))
        return (f"{ours / base_sum:.2f} times ({span[0]:.2f} to {span[1]:.2f}), "
                + ("too few runs to say" if few else f"{'within' if span[0] <= 1 <= span[1] else 'beyond'} noise"))
    out = []
    for config in configs:
        pair = [[r for r in rows if r["config"] == c] for c in (config, base)]
        both = {r["task"] for r in pair[0]} & {r["task"] for r in pair[1]}
        if config == base or not both:
            continue
        mine, theirs = ([r for r in side if r["task"] in both] for side in pair)
        out.append(f"| `{config}` | {told(mine, theirs, lambda r: float(r['total_cost_usd']), f'cost/{config}')} "
                   f"| {told(mine, theirs, _seconds, f'wall/{config}/False')} |")
    return [f"Cost and wall time against `{base}`: each task's mean a run, summed over the tasks both ran. Each 95% interval takes the "
            f"tasks with replacement, then each drawn task's runs, {DRAWS:,} times. A ratio whose interval holds 1 is within noise. The "
            "interval is too narrow with few tasks, so the verdict line decides, not this table.", "",
            "| Configuration | Cost | Wall time |", "| :- | :- | :- |", *out, ""] if out else []


def _wall_noise(pairs: list[tuple[str, list[dict], list[dict]]], base: str) -> list[str]:
    """How far each configuration's wall time against that of `base` is from noise: the summed ratio's interval and a
    sign test on the tasks slower, with and without the wakeup waits."""
    rows = []
    for config, mine, theirs in pairs:
        cells = []
        for bare in (False, True):
            span = ratio_interval(mine, theirs, lambda r: _seconds(r, bare), random.Random(f"wall/{config}/{bare}"))
            cells.append("n/a" if span is None else f"{span[0]:.2f} to {span[1]:.2f}")
        for bare in (False, True):
            ratios = [r for r in task_ratios(mine, theirs, bare) if r != 1]
            slower = sum(r > 1 for r in ratios)
            p = sign_test(slower, len(ratios))
            cells.append(f"{slower} of {len(ratios)}, " + (f"p = {p:.2f}" if p >= 0.005 else "p < 0.01"))
        rows.append(f"| `{config}` | " + " | ".join(cells) + " |")
    if not rows:
        return []
    return ["", "Each interval below takes the tasks with replacement, then each drawn task's runs, "
            f"{DRAWS:,} times, as the verdict rule does. The sign test counts the tasks whose median run was slower than "
            f"under `{base}`, ties left out. A ratio whose interval holds 1 is within noise.", "",
            f"| Configuration | Times `{base}`, 95% interval | Without the waits | Tasks slower | Without the waits |",
            "| :- | :- | :- | :- | :- |", *rows]


def _wall_time(rows: list[dict], configs: list[str]) -> list[str]:
    """What wall time and a wakeup's wait are, then each configuration's against its baseline's."""
    tables = [line for base, mine in _against(rows, configs) for line in _wall_against(rows, mine, base)]
    return [
        "### Wall time", "",
        "Wall time is the runner's clock around each run's `claude` process (`wall_ms`). A wakeup is Claude Code's "
        "`ScheduleWakeup` tool, which resumes the session later. A headless session doesn't "
        "exit while a `ScheduleWakeup` it set is still pending. So a run that set one while its agents worked, then "
        "answered without cancelling it, sat idle until it fired. `wakeup_wait_ms` is that idle time. It runs from "
        "the last entry any of the run's transcripts wrote to the wakeup's prompt, or to the end of a run the time "
        "limit stopped with the wakeup still pending. It counts only when the session and every subagent had ended "
        "their turn. A run that left no transcript has none and counts in full.", "", *tables] if tables else []


def _wall_against(rows: list[dict], configs: list[str], base: str) -> list[str]:
    """The wall time of `configs` against that of `base`, with and without the time their runs sat waiting on a wakeup they
    had set, then the runs that waited."""
    def ratio(a: float, b: float) -> str:
        return f"{a / b:.2f}" if b > 0 else "n/a"

    lines = [
        f"Each configuration is set against `{base}` over the tasks both ran. Times `{base}` divides "
        "each task's mean wall time a run, summed over the tasks, by the same sum under it. The median task ratio divides "
        "each task's median run by its median run under "
        f"`{base}`, then takes the median over the tasks.", "",
        f"| Configuration | Runs | Wall time | Times `{base}` | Wakeup waits | Without them | Times "
        f"`{base}` | Median task ratio | Without the waits |",
        "| :- | -: | -: | -: | :- | -: | -: | -: | -: |"]
    waited, pairs, every = [], [], [r for r in rows if r["config"] == base]
    for config in configs:
        mine = [r for r in rows if r["config"] == config and r["task"] in {b["task"] for b in every}]
        theirs = [r for r in every if r["task"] in {m["task"] for m in mine}]
        if not mine:
            continue
        total, bare = sum(map(_seconds, mine)), sum(_seconds(r, True) for r in mine)
        times, bare_times = (ratio(*(sum(_means(side, lambda r: _seconds(r, without)).values()) for side in (mine, theirs)))
                             for without in (False, True))
        held = sorted((r for r in mine if _waited(r) > 0), key=lambda r: -_waited(r))
        unknown = sum(r.get("wakeup_wait_ms") is None for r in mine)
        cell = f"{sum(map(_waited, held)) / 1000:,.0f} s in {len(held)} run{'s' * (len(held) != 1)}" if held else "none"
        cell += f", {unknown} run{'s' * (unknown != 1)} not recorded" if unknown else ""
        by_task = [task_ratio(mine, theirs, without) for without in (False, True)]
        lines.append(f"| `{config}` | {len(mine)} | {total:,.0f} s | {times} | {cell} | {bare:,.0f} s "
                     f"| {bare_times} | "
                     + " | ".join("n/a" if r is None else f"{r:.2f}" for r in by_task) + " |")
        waited += [(config, r) for r in held]
        if config != base:
            pairs.append((config, mine, theirs))
    lines += _wall_noise(pairs, base)
    if waited:
        lines += ["", "Runs that waited on a wakeup, the longest wait first in each configuration:", "",
                  "| Configuration | Task | Batch | Wait | Wall time |", "| :- | :- | :- | -: | -: |",
                  *[f"| `{config}` | `{r['task']}` | {r['batch']} | {_waited(r) / 1000:,.0f} s | "
                    f"{_seconds(r):,.0f} s |" for config, r in waited]]
    return [*lines, ""]


def _beyond(rows: list[dict]) -> list[str]:
    """Per configuration, what the rows record beyond pass or fail: shipped tests the answer broke, the size of its
    change, and how its failures looked (silent: the tests the brief names pass; visible: they fail). What a run
    has no figure for is left out, never read as zero."""
    out = []
    for config in sorted({r["config"] for r in rows}):
        mine = [r for r in rows if r["config"] == config]
        parts = []
        told = [r for r in mine if isinstance(r.get("tests_broken"), list)]
        if told:
            parts.append(f"{sum(bool(r['tests_broken']) for r in told)} of {len(told)} runs broke a shipped test that "
                         "passed before")
        sized = [r["diff_stats"] for r in mine if isinstance(r.get("diff_stats"), dict)]
        if sized:
            parts.append(f"median change {_median([d['lines'] for d in sized]):.0f} lines in "
                         f"{_median([d['files_changed'] + d['files_added'] + d['files_removed'] for d in sized]):.0f} files")
            left = sum(d.get("omitted") or 0 for d in sized)
            if left:
                parts.append(f"{left} changed file{'s' * (left != 1)} too big or unreadable to keep in the row, counted "
                             "as changed with their lines estimated")
        broke = [r for r in mine if r.get("quality_error")]
        if broke:
            parts.append(f"{len(broke)} of {len(mine)} runs have a quality error in the row (`quality_error`), so their "
                         "tests and change size are partial")
        failed = [r for r in mine if not r.get("passed") and isinstance(r.get("silent_wrong"), bool)]
        if failed:
            silent = sum(r["silent_wrong"] for r in failed)
            parts.append(f"{silent} silent and {len(failed) - silent} visible of {len(failed)} failures that ship tests")
        found = recall(mine)
        if found:
            parts.append(f"mean recall {found['mean']:.0%} ({found['found']:.1f} of {found['of']:.1f} items, "
                         f"{found['stray']:.1f} stray) over {found['runs']} scored runs")
        if parts:
            out.append(f"- `{config}`: " + "; ".join(parts) + ".")
    return ["### Beyond pass or fail", "", *out] if out else []


def ran_as(rows: list[dict]) -> str | None:
    """The model a session model's name ran as, where the name is another one, such as the alias `opus`: of the models
    in the usage (`models`) of every row that records any, the one that cost most. None when there is none or it is the
    name itself."""
    used = [r["models"] for r in rows if r.get("models")]
    common = set.intersection(*(set(u) for u in used)) if used else set()
    cost = lambda m: sum(float((u.get(m) or {}).get("costUSD") or 0) for u in used)
    top = max(sorted(common), key=cost) if common else None
    return top if top is not None and top not in {r.get("main_model") for r in rows} else None


def render_sessions(parts: list[tuple], meta: dict, routers: frozenset[str]) -> str:
    body = []
    for model, router, summary, every, rows, extra in parts:
        rows_here = summary + ([every] if every else [])
        model_id = ran_as(rows)
        order = list(dict.fromkeys(c for row in summary for c in row["configs"]))
        body += [f"## Results: session model `{model}`" + (f" (`{model_id}`)" if model_id else ""), "",
                 f"Every run here had `{model}` as its session model"
                 + (f" (`--model`), which ran as `{model_id}`" if model_id else "") + f"; router: `{router}`.", "",
                 *(line for base, mine in _against(rows, order) for line in _ratios(rows, mine, base)), *_table(rows_here), ""]
        for name, more, more_every in extra:
            body += [f"Verdicts for `{name}`, by the same rule:", "",
                     *[f"- {row['class']}: {row['reason']}." for row in more + ([more_every] if more_every else [])], ""]
        extra_lines = _beyond(rows)
        body += [*_quality_lines(rows_here), "", *_failed_tasks(rows, order), *_metrics(summary, rows, routers), "", *_wall_time(rows, order),
                 *([*extra_lines, ""] if extra_lines else [])]
    return "\n".join([meta.get("header", "# Benchmarks"), "", *body, meta.get("body", "")]).rstrip() + "\n"


def _problem(row: dict) -> str | None:
    """What makes a row one the page can't count, else None. A row set aside need not say how it ran."""
    cost = row.get("total_cost_usd")
    if "total_cost_usd" in row and (type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0):
        return f"total_cost_usd {json.dumps(cost)} is not a finite number of dollars, 0 or more"
    if row.get("limited_reason") is None:
        missing = [f"`{k}`" for k in ("run", "config", "passed", "total_cost_usd") if k not in row]
        if missing:
            return f"no {', '.join(missing)}"
    return None


def _jsonl(paths) -> list[dict]:
    """The rows of each file, refusing one of another row format, an empty file, a row with no run number, config, pass
    or cost, a cost that is not a finite number of dollars, and a second row of one run of a task on the same revision,
    model and configuration."""
    found, seen = [], {}
    try:
        for p in sorted(paths):
            rows = rowfile.read(p)
            if not rows:
                raise SystemExit(f"{p}: no rows; remove the file or run its round")
            numbers = [n for n, line in enumerate(Path(p).read_text(encoding="utf-8").splitlines(), 1) if line.strip()]
            for number, row in zip(numbers, rows):
                problem = _problem(row)
                if problem:
                    raise SystemExit(f"{p}:{number}: {problem}")
                if row.get("limited_reason") is None and (row.get("grade") or {}).get("verdict") != "stopped":
                    key = (row.get("main_model"), row["task"], row["task_revision"], row["config"], row["run"])
                    if key in seen:
                        raise SystemExit(f"{p}:{number}: a second row of task `{key[1]}`, config `{key[3]}`, run {key[4]} "
                                         f"on model `{key[0]}`, revision {key[2]}; the first is at {seen[key]}")
                    seen[key] = f"{p}:{number}"
            found += rows
    except rowfile.RowError as exc:
        raise SystemExit(str(exc)) from None
    return found


@dataclass(frozen=True)
class Results:
    files: list[Path]
    rows: list[dict]
    stale: list[dict]
    unsettled: list[dict]
    aside: list[dict]
    configs: list[dict]
    tasks: list[dict]
    routers: frozenset[str]
    controls: frozenset[str] = frozenset()


def router_ids(configs: list[dict]) -> frozenset[str]:
    return frozenset(c["id"] for c in configs if c.get("plugin"))


def load(paths: list[Path]) -> Results:
    """Everything the page is built from, read once whatever the order and repeats of `paths`, and only from them: a
        row with a `limited_reason` is set aside. A row on the current revision that another check graded stops it,
        since the check changed without a raise of the task's revision."""
    files = sorted({p.resolve() for p in paths})
    tasks = run.load_tasks()
    every = _jsonl(files)
    aside = [row for row in every if row.get("limited_reason") is not None]
    rows, stale, unsettled = rowfile.split([row for row in every if row.get("limited_reason") is None], tasks)
    configs = run.load_configs()
    today = {t["id"]: run.check_hash(t["dir"] / "check.py") for t in tasks}
    moved = sorted({(r["task"], str((r.get("grade") or {}).get("check_hash"))) for r in rows + unsettled
                    if r["task"] in today and (r.get("grade") or {}).get("check_hash") != today[r["task"]]})
    if moved:
        raise SystemExit("rows on a task's current revision were graded by another check; raise its revision in "
                         "task.json if the change can change a run's outcome: " + "; ".join(
                             f"`{task}`: a row graded by check {got}, today's is {today[task]}" for task, got in moved))
    return Results(files, rows, stale, unsettled, aside, configs, tasks, router_ids(configs),
                   frozenset(c["id"] for c in configs if c.get("control")))


# The apiKeySource values a run can report (https://code.claude.com/docs/en/agent-sdk/typescript#apikeysource).
PAID = {"ANTHROPIC_API_KEY": "an API key (`ANTHROPIC_API_KEY`)",
        "none": "no API key, so a login token, a bearer token or a cloud provider (`none`)"}
PROMPTS = {"delegate": "told to delegate", "plain": "the brief alone"}  # a row's `prompt`, as run.arm_settings writes it


def _cache_line(by_config: dict[str, list[dict]]) -> str:
    """Each configuration's share of input tokens read from the prompt cache, over the runs whose row records the
    three counts."""
    parts = []
    for config, group in sorted(by_config.items()):
        told, share = _cache_told(group), _cache_share(group)
        if share is None:
            parts.append(f"`{config}` " + ("no input tokens" if told else "not recorded"))
            continue
        runs = f"{len(told)} of {len(group)} runs" if len(told) < len(group) else f"{len(group)} run{'s' * (len(group) != 1)}"
        parts.append(f"`{config}` {share:.0%} ({runs})")
    return ("- Input tokens read from the prompt cache, by configuration (`cache_read_tokens` over it plus "
            "`cache_write_tokens` and `fresh_input_tokens`, the whole run's, subagents included): "
            + "; ".join(parts) + ". It counts what a run reads back, its own reuse and any prefix an earlier run left in the cache: "
            "each run has its own work dir and config folder, but the account's prompt cache is warm across runs, so a "
            "run's cost depends on the runs before it.")


def _per_config(rows: list[dict]) -> str:
    """How many of `rows` each configuration had and what they cost, so one arm losing more runs shows."""
    return ", ".join(f"`{c}` {n} for ${sum(r.get('total_cost_usd') or 0 for r in rows if r['config'] == c):.2f}"
                     for c, n in sorted(Counter(r["config"] for r in rows).items()))


def _left_out(results: Results) -> list[str]:
    """Page lines on the runs no table counts: set aside, stopped, with a broken check, or on an earlier revision."""
    rows, found = results.rows, results.aside
    own = {"plugin_not_loaded": "router run(s) are set aside, outside the results, because the plugin did not load: "
                                "the run's `system/init` event didn't list it or reported a plugin error "
                                "(https://code.claude.com/docs/en/headless)",
           "other_router": "run(s) are set aside, outside the results, because they loaded a copy of Model Router that "
                           "their configuration doesn't have, as managed settings can add one",
           "no_start": "run(s) are set aside, outside the results, because `claude` stopped before its stream began "
                       "(no `system/init` event and no result), as when the sandbox can't start",
           "no_result": "run(s) are set aside, outside the results, because `claude` ended before it gave a result and the bench "
                        "hadn't stopped it, as when the machine runs out of memory",
           "router_silent": "router run(s) are set aside, outside the results, because a subagent ran but the "
                            "router has no call on record, so its hooks never acted",
           "plugin_changed": "router run(s) are set aside, outside the results, because a file of the plugin copy "
                             "they loaded was added, changed or removed during the run"}
    unserved = [row for row in found if row.get("limited_reason") not in own]
    lines = []
    for reason, text in own.items():
        mine = [row for row in found if row.get("limited_reason") == reason]
        if mine:
            lines.append(f"- {len(mine)} {text}. By configuration: {_per_config(mine)}. Their raw lines are under "
                         "`bench/results/limited/`.")
    if unserved:
        reasons = [r.get("limited_reason") for r in unserved]
        again = sum(any(o["task"] == r["task"] and o["config"] == r["config"] and o["started_at"] > r["started_at"]
                        for o in rows) for r in unserved)
        parts = [f"{reasons.count('network')} lost the network"] * ("network" in reasons) + \
                [f"{reasons.count('limit')} hit a rate, session or weekly limit or a 5xx server error"] * ("limit" in reasons) + \
                [f"{reasons.count('api_error')} got an account error (a bad or revoked key, no credit, a spend limit "
                 "or a model the account can't use), whatever was spent"] * ("api_error" in reasons) + \
                [f"{reasons.count('api_rejected')} had a request the API rejected with a 4xx status, at no cost"] \
                * ("api_rejected" in reasons)
        lines.append(f"- {len(unserved)} run(s) are set aside, outside the results, because the API stopped serving "
                     f"them, before or during the task: {', '.join(parts)}. By configuration: {_per_config(unserved)}. "
                     f"{again} of them were run again later on the same task and "
                     "configuration, and none counts for or against a configuration. Their raw lines, with the reason, "
                     "are under `bench/results/limited/`.")
    broke = [r for r in results.unsettled if r["grade"]["verdict"] == "broken"]
    halted = [r for r in results.unsettled if r["grade"]["verdict"] == "stopped"]
    if broke:
        names = sorted({r["task"] for r in broke})
        lines.append(f"- {len(broke)} run(s) (${sum(r['total_cost_usd'] for r in broke):.2f}) are "
                     "set aside, though they stay in the results files: the pass check of "
                     + ", ".join(f"`{n}`" for n in names) + " broke on them (exit code 2, a bug in the check), so "
                     f"none counts as solved or failed. By configuration: {_per_config(broke)}. Each raw line's `grade` "
                     "has the check's error.")
    if halted:
        lines.append(f"- {len(halted)} run(s) (${sum(r['total_cost_usd'] for r in halted):.2f}) are set aside, though "
                     "they stay in the results files: the bench itself stopped them before their check finished (an "
                     "interrupt, SIGTERM or an error in the harness), so none counts as solved or failed, and the same "
                     f"command run again runs them again. By configuration: {_per_config(halted)}. Each raw line's "
                     "`grade.reason` says what stopped it.")
    for task in results.tasks:
        old = [r for r in results.stale if r["task"] == task["id"]]
        if old:
            changes = "; ".join(f"revision {n}: {why}" for n, why in sorted(task.get("revisions", {}).items(), key=lambda item: (len(item[0]), item[0])))
            lines.append(f"- `{task['id']}` is at revision {task['revision']}; {len(old)} of its runs "
                         f"(${sum(r['total_cost_usd'] for r in old):.2f}) ran on an earlier revision ({changes}), so "
                         f"they are left out of every table. By configuration: {_per_config(old)}.")
    return lines


def _notes(results: Results) -> list[str]:
    """Page lines on the runs left out, and on what the counted runs had and hit, by batch too."""
    rows, lines = results.rows, _left_out(results)
    by_config: dict[str, list[dict]] = {}
    for r in rows:
        by_config.setdefault(r["config"], []).append(r)
    lines.append("- Budget cap of a run (`--budget`, recorded as `budget_usd`): " + "; ".join(
        f"${cap:.2f} in {n} run{'s' * (n != 1)}" for cap, n in sorted(Counter(r["budget_usd"] for r in rows).items())) + ".")
    passing = [r for r in rows if r.get("stopped_by") and rowfile.STOPPED_PASSES in str((r.get("grade") or {}).get("reason"))]
    lines.append("- Runs the harness stopped, by configuration: " + "; ".join(
        f"`{c}` {sum(bool(r.get('stopped_by')) for r in group)} of {len(group)}"
        + (f" ({_stops(group)})" if any(r.get("stopped_by") for r in group) else "")
        for c, group in sorted(by_config.items())) + ". They count as failed whatever their files held, so a "
        "budget or timeout set too low shows here (`stopped_by`)." + (
            f" Grading again showed that the files of {len(passing)} of them, on {_names(sorted({r['task'] for r in passing}))}, "
            "pass the check; by this rule those runs stay failed." if passing else ""))
    lines.append("- Runs with a Bash denial, by configuration: " + "; ".join(
        "`{}` {} of {}".format(c, *bash_denials(group)) for c, group in sorted(by_config.items())) + ".")
    lines.append(_cache_line(by_config))
    managed = sum(bool(r.get("managed_settings")) for r in rows)
    if managed:
        lines.append(f"- {managed} run(s) here ran on a machine with managed settings files or a macOS plist, which "
                     "a run loads whatever its own settings say; each raw line's `managed_settings` names them.")
    others = Counter((r["config"], name) for r in rows for name in r.get("other_plugins") or [])
    if others:
        lines.append("- Runs that loaded a plugin their configuration doesn't name (`other_plugins`): " + ", ".join(
            f"`{name}` in {n} of `{c}`" for (c, name), n in sorted(others.items())) + ".")
    batches: dict[str, Counter] = {}
    for r in rows:
        batches.setdefault(r["config"], Counter())[r["batch"]] += 1
    lines.append("- A verdict compares the router only with a baseline that ran each task the same number of times "
                 "in each batch, since pass rates and the prompt cache drift between batches. Batches, by "
                 "configuration: "
                 + "; ".join(f"`{c}` " + ", ".join(f"{b} ({n})" for b, n in sorted(batches[c].items()))
                             for c in sorted(batches)) + ".")
    ends = [(r, datetime.fromisoformat(r["started_at"]), datetime.fromisoformat(r["started_at"]) + timedelta(milliseconds=r["wall_ms"]))
            for r in rows]
    meet = Counter(a["batch"] for a, start, end in ends
                   if any(b["batch"] != a["batch"] and start < stop and begin < end for b, begin, stop in ends))
    if meet:
        lines.append("- Batches that ran at the same time shared the account, its prompt cache and its rate limits. "
                     "Runs that overlapped a run of another batch (from `started_at` for `wall_ms`), by batch: "
                     + ", ".join(f"{b} ({n})" for b, n in sorted(meet.items())) + ".")
    unseen = [r for r in rows if r.get("cost_source") == "transcripts"]
    if unseen:
        lines.append(f"- {len(unseen)} run(s) (${sum(r['total_cost_usd'] for r in unseen):.2f}) have no result and are "
                     "priced from their saved transcripts, which are not published (git ignores `transcripts/`), so "
                     "their cost can't be rechecked from the results files.")
    unknown = [r for r in rows if r.get("cost_source") == "budget"]
    if unknown:
        lines.append(f"- {len(unknown)} run(s) (${sum(r['total_cost_usd'] for r in unknown):.2f}) have no known cost and are charged "
                     f"their whole budget, in the verdicts too (`cost_source`). By configuration: {_per_config(unknown)}.")
    inherit, bases = Counter(), set(BASES.values())
    # By the model each session model's name ran as, so an alias's own model is not read as another one.
    ran = {m: ran_as([r for r in rows if r.get("main_model") == m]) or m for m in {r.get("main_model") for r in rows}}
    for r in rows:
        if r["config"] in bases:
            for name, usage in r["models"].items():
                if name != ran[r.get("main_model")]:
                    inherit[(r["config"], r["main_model"], name)] += usage.get("costUSD") or 0.0
    for (base, main_model, name), usd in sorted(inherit.items()):
        if not usd:
            continue
        every = sum(u.get("costUSD") or 0.0 for r in rows if r["config"] == base and r.get("main_model") == main_model
                    for u in r["models"].values())
        who = sorted({a["agent"] for r in rows if r["config"] == base and r.get("main_model") == main_model
                      for a in r.get("agent_calls") or [] if a.get("ran_on") == name})
        share = f"{usd / every:.0%}"
        share = f"Under 1% (${usd:.4f})" if share == "0%" else share
        lines.append(f"- `{base}` on `{main_model}`: not every agent ran on the session model. {share} "
                     f"of that configuration's cost ran on `{name}`" + (f" ({', '.join(f'`{w}`' for w in who)})" if who else "")
                     + ", so it is not an all-session-model baseline there.")
    return lines


def _build_name(digest: str, rows: list[dict]) -> str:
    """The plugin version the rows of a build record."""
    versions = {v for r in rows if r.get("plugin_hash") == digest
                for v in [r.get("plugin_version")] if isinstance(v, str) and v}
    return f"version {versions.pop()}" if len(versions) == 1 else "an unnamed build"


def _builds_text(rows: list[dict], configs: list[dict]) -> str:
    """The plugin builds the router runs loaded. When a configuration with a `patch` ran, each build is named with the
    configurations that loaded it, so a patched copy's own `plugin_hash` doesn't read as another release."""
    patched = {c["id"] for c in configs if c.get("patch")}
    builds = sorted({r["plugin_hash"] for r in rows if r.get("plugin_hash")})
    users = {h: sorted({r["config"] for r in rows if r.get("plugin_hash") == h}) for h in builds}
    if not any(name in patched for names in users.values() for name in names):
        return (" The Model Router runs loaded " + ", ".join(f"{_build_name(h, rows)} (`plugin_hash` `{h}`)"
                                                           for h in builds) + ".") if builds else ""
    return "".join(f" The runs of {' and '.join(f'`{c}`' for c in users[h])} loaded {_build_name(h, rows)}"
                   + (f" with the `patch` of `{users[h][0]}` in `bench/configs.json`" if users[h][0] in patched else "")
                   + f" (`plugin_hash` `{h}`)." for h in builds)


def _led(rows: list[dict]) -> str:
    """The session models of the runs, and in how many the prompt told the session to hand its work to subagents."""
    models = sorted({r["main_model"] for r in rows})
    named = [f"`{m}`" + (f" (`{ran}`)" if (ran := ran_as([r for r in rows if r["main_model"] == m])) else "") for m in models]
    told = sum(r["prompt"] == "delegate" for r in rows)
    who = "every one was" if told == len(rows) else "none was" if not told else f"{told} of {len(rows)} were"
    return f"The sessions ran on {' and '.join(named)}, and {who} told to hand the work to subagents."


def _unmeasured(rows: list[dict]) -> str:
    """A sentence on the plugin in this repository, where every router run loaded an older version. It names no number, so a
    release doesn't put the page out of date."""
    def parts(version: object) -> tuple[int, ...]:
        return tuple(map(int, version.split("."))) if isinstance(version, str) and re.fullmatch(r"\d+(\.\d+)*", version) else ()
    now = json.loads((run.PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    ran = [parts(r.get("plugin_version")) for r in rows if r.get("plugin_hash")]
    return (" The plugin in this repository is a later version, which has not been measured yet, so nothing here says how "
            "that one does.") if ran and all(() < version < parts(now) for version in ran) else ""


def _joined(texts) -> str:
    """Texts with commas and an `and` before the last."""
    texts = list(texts)
    return " and ".join([", ".join(texts[:-1]), texts[-1]] if len(texts) > 1 else texts)


def _names(ids) -> str:
    return _joined(f"`{i}`" for i in ids)


def _regraded(results: Results) -> str | None:
    """What the page says of the runs regrade.py graded again: which checks were mended after them and what changed in
    each (its task.json's `revisions`), on how many runs a check only broke, and each arm's solved runs before and now."""
    every = [r for r in results.rows if r.get("graded_before")]
    if not every:
        return None
    again = [r for r in every if r["graded_before"]["grade"].get("check_hash") != r["grade"]["check_hash"]]
    broke = len(every) - len(again)
    mended = {t["id"]: t for t in results.tasks if any(r["task"] == t["id"] for r in again)}
    shared: dict[str, list[str]] = {}  # a change and the tasks it was made to
    for name, task in mended.items():
        since = min(r["graded_before"]["task_revision"] for r in again if r["task"] == name)
        for n, text in sorted(task.get("revisions", {}).items(), key=lambda item: int(item[0])):
            for change in text.split("; ") if int(n) > since else []:
                shared.setdefault(change, []).append(name)
        if since == task["revision"]:
            shared.setdefault("its check was made stricter with no new revision", []).append(name)
    changes: dict[tuple, list[str]] = {}
    for change, names in shared.items():
        changes.setdefault(tuple(names), []).append(change)
    arms, lost = [], 0
    for config in sorted({r["config"] for r in results.rows}):
        verdicts = [(bool((r.get("graded_before") or r)["passed"]), bool(r["passed"])) for r in results.rows if r["config"] == config]
        arms.append(f"`{config}` {sum(was for was, _ in verdicts)} and {sum(now for _, now in verdicts)} "
                    f"({sum(was != now for was, now in verdicts)} changed)")
        lost += sum(was and not now for was, now in verdicts)
    several = len(mended) != 1
    return " ".join([
        *[f"**The check{'s' * several} of {len(mended)} task{'s' * several} had faults and {'were' if several else 'was'} mended "
          f"after these runs.** All {len(again)} runs of {'those tasks' if several else 'that task'}, in every arm, were then graded again "
          "from the work they left, and none was run again."] * bool(again),
        *[f"{_names(names)}: {'; '.join(texts)}." for names, texts in changes.items()],
        *[f"The check could not finish on {broke} run{'s' * (broke > 1)}, and the same check graded {'them' if broke > 1 else 'it'} "
          "later."] * bool(broke),
        f"Solved before and now: {', '.join(arms)}.",
        f"{lost or 'No'} run{'s' * (lost > 1)} went from solved to failed.",
        "Each raw line keeps its first grade in `graded_before`."])


BUDGET_TOLD = ("Claude Code tells the main conversation of each run its budget and what it has spent so far, since each has a hard cap "
               "(`--max-budget-usd`). An agent is told the same from its first tool call on. A session without the cap isn't told, and may "
               "spend more freely.")
OLD_ROUND = "https://github.com/crisnahine/claude-code-model-router/blob/v0.2.9/docs/BENCHMARKS.md"


def _rule() -> list[str]:
    """How a verdict is reached, the same whether the page has rows or none yet."""
    looks, bounds = _joined(map(str, LOOKS)), _joined(map(str, LOOKS.values()))
    return [
        "## How a verdict is reached", "",
        "The rule is fixed before the first run that counts. The router gets one verdict against each baseline.", "",
        "- A task counts as solved only when its check passes. Some checks allow a slip or two. A run that the time limit or the budget cap stopped counts "
        "as failed, whatever its files hold.",
        "- The router's runs and the baseline's are paired by task. The pass-rate gap is the mean of the tasks' gaps.",
        "- The cost of a run is compared twice, on each task's mean. The tasks' log ratios weigh every task the same. Their differences in "
        "dollars say whether all the tasks together cost less.",
        f"- The study is read after {looks} runs of each task, on those first runs, and the first look that decides ends it. "
        f"Runs past {max(LOOKS)} are not read.",
        f"- **WIN**: a run costs less beyond noise in both comparisons, and the lower bound of the pass-rate gap is above minus {MARGIN_TEXT}. "
        f"All three bounds use z {bounds} at the four looks.",
        "- **LOSE**: the pass rate is behind beyond noise, or a run costs more beyond noise in both comparisons and the upper bound of the pass-rate "
        f"gap is below plus {MARGIN_TEXT}. The bounds use z {LOSE_Z} before the last look and {LAST_LOSE_Z} at it.",
        f"- As a screen for harm, an exact one-sided test at {ALPHA:.0%} that puts the solved runs behind the baseline's is a LOSE too. "
        "So a gap that the margin allows can still lose.",
        f"- **No difference shown**: anything else. It doesn't mean that the two are equal. A pass-rate gap under minus {abs(FUTILITY) * 100:.0f} "
        "points at a look before the last ends the study here.",
        "- **No verdict**: the runs can't be compared. The line then says why, such as two Claude Code versions, two plugin builds, "
        "another budget, or code with uncommitted changes.",
        f"- Nor is there a verdict when Bash was denied in more than {DENIAL_SHARE:.0%} of either's runs, or when runs of the baseline that "
        "were stopped would decide it.",
        "- Pass-rate bounds come from every way to draw the tasks, and then each task's runs, with replacement. Each task's "
        "runs get one solved and one failed run added, so a task solved every time still has spread.",
        "- Each cost bound is a Student t bound with one degree of freedom less than there are tasks, so it needs at least 2 tasks.",
        "- A row is LOSE when any baseline beats the router, and WIN only when the router beats every baseline. A configuration that "
        "forces one model on every agent is read the same way but decides nothing.", "",
        *_error_rates()]


def _simulated(case: str, code: str) -> str:
    share = SIMULATED[case][code]
    return f"{share:.0%}" if share >= 0.01 else "under 1%"


def _error_rates() -> list[str]:
    """How often the rule is right and wrong, by simulation."""
    def told(case: str) -> str:
        return f"WIN in {_simulated(case, 'WIN')} and LOSE in {_simulated(case, 'LOSE')} of the studies."
    return [
        "How often this rule is right or wrong, in 2,000 made-up studies of each kind ([`bench/simulate.py`](../bench/simulate.py)). Each has "
        "35 tasks, a run is solved 9 times in 10, and costs spread as in the round of 0.2.9:", "",
        "- A router that costs the same and solves as much: " + told("equal") + " The screen for harm is read at every look, "
        f"so over a whole study a false LOSE is likelier than its {ALPHA:.0%}.",
        "- One that saves on small tasks and pays as much more on dear ones: " + told("same bill"),
        "- One that costs 40% less but solves 10 points less: " + told("worse"),
        "- One that costs 15% less and solves as much: " + told("cheaper"), ""]


def _empty_page(results: Results) -> dict:
    """The page while no run of this version is on record: what the shorter rounds found, what will be measured, against what and by which rule."""
    own, left_out = pairs(results.configs), _left_out(results)
    book = json.loads((BENCH / "headline.json").read_text(encoding="utf-8"))  # the newest round's figures, by tools/headline.py
    s, newest, fable = book["said"], *(Path(book["hand"][name]["page"]).name for name in ("round", "fable"))
    return {"header": "\n".join([
        "# Benchmarks", "",
        f"**The newest result for single requests, of {s['month']}: Model Router won against {s['opus']} alone.** With its option `session_routing` at {s['setting']}, a task cost {s['saved']} on average (95% range {s['saved_range']}), and all {s['tasks']} tasks together {s['saved_all']} in dollars. It solved {s['solved']} runs, and Opus alone {s['solved_opus']}. Plain {s['sonnet']} cost {s['sonnet_saved']} and solved {s['solved_sonnet']}. Against plain Sonnet the work cost {s['over_sonnet']} per task with Model Router, and {s['over_sonnet_all']} in dollars. It solved {s['router_to_sonnet_apart']} (95% range {s['router_to_sonnet_apart_range']}). By the same rule plain Sonnet would have won against Opus too, at a lower price. {s['ran']} [Read the benchmark on {s['opus']}]({newest}). "
        "By the longer round that this page describes below, this version has not been measured yet.", "",
        "By default the option is at `auto`. That sorts prompts the same way, but only in [an Opus 5.6 session at `medium` effort or below where nothing names a model](GUIDE.md#session-routing), and not in `claude -p`. **Where the option doesn't act we claim no saving in an Opus session**: our rounds without it proved none there.", "",
        f"**In a {s['fable']} session work with agents cost {s['agents_fable']} with no option changed.** Model Router won that round, of {s['agents_month']}, by a rule fixed before the first paid run. It ran {s['agents_of']} tasks that a command starting agents set off, at `medium` effort, with and without Model Router, in a Fable 5.2 and in an Opus 5.6 session. In the Fable 5.2 session a task cost {s['agents_fable']} on average with Model Router (95% range {s['agents_fable_range']}). In the Opus 5.6 session it cost {s['agents_opus']} ({s['agents_opus_range']}), but in dollars that isn't proven ({s['agents_opus_usd_range']} a task), so we claim no saving there. Each side solved {s['agents_fable_solved']} of {s['agents_every']} tasks, one run each, so these tasks can't show a loss of quality. One of them, a hard one, isn't in the cost. The tasks don't show that you need Fable, since plain Opus 5.6 solved them too, for {s['agents_plain_opus_bill']}, against {s['agents_fable_bill']} on Fable with Model Router. We had widened a line of its guide after reading sessions on these tasks, so the round doesn't tell what it saves on other work. [Read this before you quote it](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md#before-you-quote-this).", "",
        f"**An earlier version had won the same tasks in a {s['fable']} session.** In {s['fable_month']} it took off {s['fable_medium'].split()[0]} a task at medium effort and "
        f"{s['fable_xhigh'].split()[0]} at `xhigh`. With it at `xhigh` the work cost {s['fable_cross']} as much as without it at medium (95% range {s['fable_cross_range']}), and a plain {s['opus']} "
        "session solved the same tasks for less. In the table it counts with the first run of each task, and three tasks ran twice more. Of the 6 repeats on each side, 3 failed without Model Router and none with it. "
        "[Read this before you quote it](" + fable + "#before-you-quote-this).", "",
        "| What was compared | Verdict | Cost | Solved |",
        "| :- | :- | :- | :- |",
        f"| [{s['opus']}, {s['date']}]({newest}): {s['tasks']} requests in an {s['opus']} session, with the option at {s['setting']} and without the plugin | "
        f"**Won**, by a rule fixed first | **{s['saved']}** per task, {s['saved_all']} in all | {s['solved']}, against {s['solved_opus']} |",
        f"| The same round: plain {s['sonnet']} against {s['opus']}, both without the plugin | Would have won too | {s['sonnet_saved']} per task, "
        f"{s['sonnet_all']} in all | {s['solved_sonnet']} of {s['runs']}, against {s['solved_opus']} |",
        "| [Opus 5.6, 26 December 2026](BENCHMARK_OPUS_5.6_2026-12-26.md): 40 everyday requests in an Opus 5.6 session, with the option at `auto` on an earlier build, and without the plugin | "
        "**Won**, by a rule fixed first | **22% less** per task, 14% less in all | 233 of 240, against 237 |",
        "| The same round: plain Sonnet 5.6 against Opus 5.6, both without the plugin | Would have won too | 47% less per task, "
        "46% less in all | 234 of 240, against 237 |",
        "| [Opus 5.6, work with agents](BENCHMARK_0.3.1.md): 21 long tasks that start agents, as installed, at medium effort | No proven difference | 6% less per task over 20 of them, "
        "not proven | 21 of 21, against 21 |",
        "| The same round: these tasks at `xhigh` | No proven difference | 20% less per task over 20 of them, but more dollars in all | 20 of 21, against 21 |",
        f"| [{s['fable']}, work with agents]({fable}): the same tasks in a {s['fable']} session, at medium effort | **Costs less**, by a rule fixed first | "
        f"**{s['fable_medium']}** per task over {s['fable_tasks']} of them ({s['fable_medium_range']}) | {s['fable_medium_solved']}, against {s['fable_medium_plain_solved']} |",
        f"| The same round: these tasks at `xhigh` | **Costs less** | **{s['fable_xhigh']}** per task over {s['fable_tasks']} of them ({s['fable_xhigh_range']}) | {s['fable_xhigh_solved']}, against {s['fable_xhigh_plain_solved']}, where two runs were ended for their price |",
        f"| [Fable 5.2 and Opus 5.6, work with agents, December 2026](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md): the same tasks with a newer build, in a Fable 5.2 session at medium effort | **Won**, by a rule fixed first: costs less | **{s['agents_fable']}** per task over {s['agents_of']} of them ({s['agents_fable_range']}) | {s['agents_fable_solved']} of {s['agents_every']}, against {s['agents_fable_plain_solved']} |",
        f"| The same round: in an Opus 5.6 session | No proven difference in dollars | {s['agents_opus']} per task over {s['agents_of']} of them ({s['agents_opus_range']}) | {s['agents_opus_solved']} of {s['agents_every']}, against {s['agents_opus_plain_solved']} |",
        f"| [0.2.9]({OLD_ROUND}): the last full round, on a version that chose models by other rules. At least 9 of its 24 checks could fail a right "
        "answer | No difference shown | No difference shown | 93 of 96, against 92 |",
        "| [Late answers](LATE_ANSWERS.md): Sonnet against Opus late in two long sessions, without the plugin | Passed | Not its question | 20 of 20, against 20 |"]),
        "body": "\n".join([
            "## The longer round", "",
            "It asks two questions: does a session cost less with the router, and is its work as good? [The strategy](STRATEGY.md#still-open) says which round comes next. Each task in "
            "[`bench/tasks/`](../bench/tasks) runs several times under each configuration, and a script checks what each run leaves. "
            f"Cost is what Claude Code reports, at list price. {BUDGET_TOLD}", "",
            *[f"- `{c['id']}`: {c['description']}." for c in results.configs], "",
            "The router is judged against Claude Code without it, given the same prompt: "
            + _joined(f"`{r}` against `{b}`" for r, b in own.items()) + ". The configurations that force one model on every agent show "
            "what a simpler choice would do.", "",
            *_rule(),
            *(["## Runs left out", "", *left_out, ""] if left_out else []),
            "[bench/README.md](../bench/README.md) says how a run works, and how to run one."])}


def _reading() -> list[str]:
    """How to read the figures of a page with rows."""
    return [
        "## How to read it", "",
        "- Cost per solved task is what a configuration spent on a task class over the runs it solved, so failed runs count against it.",
        "- Each cell shows its own configuration's figures, and no verdict rests on them. The pass rate has its exact 95% binomial "
        f"(Clopper-Pearson) interval. Cost per solved task has a 95% bootstrap interval over the runs ({DRAWS:,} resamples), with n/a for "
        "a bound where too many resamples solved nothing.",
        f"- The `{ALL}` row of each table is judged over every task in it. A class with few tasks can't show the margin, so read that row "
        f"first, and a class for a LOSE only. That can be chance too: with classes of 4 tasks, {_simulated('class', 'LOSE')} of the simulated studies "
        "of an equal router have a class that says LOSE.",
        f"- A row is saturated when an exact one-sided test ({ALPHA:.0%}, at least {MIN_RUNS} runs of each) doesn't show `{SPLIT_WEAK}` "
        f"solving fewer runs than `{SPLIT_STRONG}`. Its tasks then don't tell a small model's agents from a strong one's, and an equal pass "
        "rate there says nothing about quality.",
        "- Rank is the router's place by cost per solved task among itself and the baselines, over the tasks each shared with it. It "
        "orders the costs seen and tests nothing.",
        "- A second configuration that loads the plugin has its own column and is never a baseline.",
        "- Wall time is the runner's clock around the `claude` process (`wall_ms`): p50 is the median, p90 the nearest-rank percentile.",
        "- Cache is the cache-read tokens over [all input tokens](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), "
        "over every model that ran.",
        "- Model named and effort count the Agent calls that set their own (`agent_calls`). Under Model Router the model a call ran on can "
        "be another one.",
        "- Accuracy by level is the pass rate of the runs whose spawns all got one level, by that level. Escalated counts the spawns the "
        "router ran as a redo.", ""]


COMMANDS = ["```bash",
            "python3 bench/run.py --tasks <ids> --configs <ids> --runs <n> --budget <usd> --max-total <usd> "
            "--out bench/results/<name>.jsonl",
            'python3 bench/analyze.py "bench/results/*.jsonl" "bench/results/limited/*.jsonl" --out docs/BENCHMARKS.md',
            "```", ""]


def _page(results: Results, summary: list[dict], others: list[dict]) -> dict:
    """The page's head and body from the rows of each table's own router (`summary`) and of the other judged ones (`others`)."""
    rows, files, tasks = results.rows, results.files, results.tasks
    if not rows:
        return _empty_page(results)
    total = sum(r["total_cost_usd"] for r in rows)
    versions = sorted({r["claude_version"] for r in rows})
    main = sorted({r["main_model"] for r in rows})
    dates = sorted(r["started_at"][:10] for r in rows)
    used = sorted({r["config"] for r in rows})
    described = {c["id"]: c["description"] for c in results.configs}
    models: dict[str, list[float]] = {}
    agents: dict[str, dict[str, int]] = {}
    for r in rows:
        for name, usage in r["models"].items():
            models.setdefault(name, []).append(usage.get("costUSD") or 0.0)
        for name, count in (r.get("agents_started") or {}).items():
            agents.setdefault(r["config"], {}).setdefault(name, 0)
            agents[r["config"]][name] += count
    paid: dict[str, Counter] = {}
    prompts: dict[str, Counter] = {}
    for r in rows:
        paid.setdefault(r["main_model"], Counter())[r["auth"]] += 1
        prompts.setdefault(r["config"], Counter())[r["prompt"]] += 1
    saturated = sum(bool(row["quality"]["saturated"]) for row in summary)
    every = [row for row in summary if row["class"] == ALL]
    counted = sorted({r["task"] for r in rows})
    brief = {t["id"]: t for t in tasks}
    header = "\n".join([
        "# Benchmarks", "",
        f"Cost and quality of Model Router against Claude Code without it. {len(rows)} runs, "
        f"${total:.2f} at list price, on {dates[0]}" + (f" to {dates[-1]}" if dates[-1] != dates[0] else "")
        + f", with Claude Code {' and '.join(v.split(' (')[0] for v in versions)}. {_led(rows)}"
        + _builds_text(rows, results.configs) + _unmeasured(rows),
        "",
        "No row here has a verdict against any baseline: the runs can't support one (each row's line says why). "
        "Claim nothing from them beyond what the raw data shows."
        if summary and all(row["status"] == "REFUSED" for row in summary + others) else
        "Claim \"cheaper\" only against a baseline the router has a WIN against, and link its raw data.",
        *(["", regraded] if (regraded := _regraded(results)) else []),
        *(["", f"{saturated} of {len(summary)} rows below are saturated ({sum(bool(r['quality']['saturated']) for r in every)} "
              f"of {len(every)} `{ALL}` rows): on their tasks the cheapest forced baseline, `{SPLIT_WEAK}` (every subagent "
              f"on Haiku), wasn't shown to solve fewer runs than `{SPLIT_STRONG}` (subagents on the session model), so "
              "an equal pass rate there says nothing about quality."] if saturated else []),
    ])
    body = "\n".join([
        *_rule(), *_reading(),
        "## Setup", "",
        f"- Claude Code: {', '.join(versions)}. Session models, as `--model` names them: "
        + (", ".join(m + (f" (run as `{ran}`)" if ran else "")
                     for m in main for ran in [ran_as([r for r in rows if r["main_model"] == m])]) or "n/a")
        + ", one results table each. Inside a table every configuration ran on that session model.",
        "- How the runs were paid for, by session model (`auth`, the `apiKeySource` of the run's `system/init` event): "
        + "; ".join(f"`{model}`: " + "; ".join(
            f"{PAID.get(how, f'`{how}`') if how else 'not recorded'} in {n} run{'s' * (n != 1)}"
            for how, n in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0]))))
            for model, counts in sorted(paid.items())) + ".",
        "- Configurations run: " + "; ".join(f"`{c}` ({described.get(c, '?')})" for c in used) + ".",
        "- Models that ran, with Claude Code's list-price cost across all runs: "
        + "; ".join(f"`{name}` ${sum(costs):.4f} over {len(costs)} runs" for name, costs in sorted(models.items()))
        + ". Each run's raw line also carries the list prices of those models in `bench/prices.json`.",
        "- Agents started, by configuration, counted from the Agent calls in the run's stream (`agents_started`): "
        + "; ".join(f"`{c}` " + (", ".join(f"{name} x{n}" for name, n in sorted(agents.get(c, {}).items())) or "none")
                    for c in used) + ".",
        *_notes(results),
        "- Prompt, by configuration (`prompt`): " + "; ".join(
            f"`{c}` " + ("rows disagree: " if len(counts) > 1 else "") + ", ".join(
                f"{PROMPTS[p]} (`{p}`) in {n} run{'s' * (n != 1)}"
                for p, n in sorted(counts.items()))
            for c, counts in sorted(prompts.items())) + ".",
        "- Each run starts in a fresh copy of the task's files with a Claude Code config folder of its own, and can't read the answers. "
        "[What a run is](../bench/README.md#what-a-run-is) says what else it gets and what is kept from it.",
        f"- {BUDGET_TOLD}",
        "- Cost is Claude Code's `total_cost_usd`, subagents included: an [estimate at list "
        "price](https://code.claude.com/docs/en/agent-sdk/cost-tracking) and not a bill. A run with no result is priced from its "
        "transcripts, or charged its whole budget (`cost_source`).",
        "- The runner shuffles the run order with a seed each raw line records (`order_seed`), so no configuration "
        "always runs first or at one time of day.", "",
        "## Task set", "",
        f"The tables count runs of these {len(counted)} tasks:", "",
        *[f"- `{t}` ({brief[t]['class']}): {brief[t]['brief']}" if t in brief else
          f"- `{t}` ({next(r['class'] for r in rows if r['task'] == t)})" for t in counted], "",
        "Defined under `bench/tasks/` with no counted run: "
        + (", ".join(f"`{t['id']}`" for t in tasks if t["id"] not in counted) or "none") + ".", "",
        "Each task's files and pass check are under `bench/tasks/<id>/`. Each check fails on the files as shipped "
        "and passes on a reference answer (`tests/test_bench.py`).", "",
        "## Raw data and commands", "",
        *[f"- [`{name}`](../{name})" for f in files for name in ["bench/results/" + "limited/" * (f.parent.name == "limited") + f.name]], "",
        *COMMANDS,
        "Defined in `bench/configs.json` but not run here: "
        + (", ".join(f"`{c['id']}`" for c in results.configs if c["id"] not in used) or "none") + ".", "",
        "Not covered yet: a prompt cache held cold or warm on purpose. The account's cache is warm across runs.",
    ])
    return {"header": header, "body": body}


def build_page(results: Results, router: str | None = None, current: str | None = None) -> str:
    parts = sessions(results, router)
    summary = [row for part in parts for row in part[2] + ([part[3]] if part[3] else [])]
    others = [row for part in parts for _, classes, every in part[5] for row in classes + ([every] if every else [])]
    kept = bool(current and current.startswith(HEAD_START) and HEAD_END in current)
    head = current.split(HEAD_END, 1)[0] + HEAD_END if kept else ""
    page = head + render_sessions(parts, _page(results, summary, others), results.routers)
    return page


def check(results: Results, out: Path, current: str | None, router: str | None = None) -> list[str]:
    """Why `out`, whose text is `current`, doesn't match the results."""
    return [f'{out}: out of date, run python3 bench/analyze.py "bench/results/*.jsonl" "bench/results/limited/*.jsonl" --out {out}'] \
        if current != build_page(results, router, current) else []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", nargs="*", help="results files; a pattern that matched none is no file")
    parser.add_argument("--router", help="the router configuration the tables judge (default: the first one "
                                             "configs.json marks judged that has rows)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="fail when --out differs from the page the results give")
    args = parser.parse_args(argv)
    try:
        current = args.out.read_text(encoding="utf-8") if args.out.is_file() else None
    except (OSError, UnicodeDecodeError):
        current = None
    # A shell passes a pattern that matched no file as it is.
    results = load([Path(p) for arg in args.results for p in (glob.glob(arg) or ([] if re.search(r"[*?[]", arg) else [arg]))])
    ran = {r["config"] for r in results.rows}
    if args.router and ran and args.router not in ran:
        raise SystemExit(f"--router {args.router}: these results have no run of it, only of {', '.join(sorted(ran))}")
    if not args.check:
        args.out.write_text(build_page(results, args.router, current), encoding="utf-8")
        return 0
    problems = check(results, args.out, current, args.router)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
