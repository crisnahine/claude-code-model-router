"""Turn bench results into docs/BENCHMARKS.md: pass rate (exact 95% binomial interval) and cost per solved task
(95% bootstrap interval) for each task class and configuration, and one verdict per baseline from paired per-task
differences, withheld when the runs can't support one.

  python3 bench/analyze.py bench/results/*.jsonl --out docs/BENCHMARKS.md
  python3 bench/analyze.py bench/results/*.jsonl --out docs/BENCHMARKS.md --check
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
from typing import NamedTuple, Optional
from fractions import Fraction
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
DRAWS = 2000  # bootstrap resamples for every interval the page prints
# Looks fixed before any judged round, by runs of each task per arm (one run a task per round): the z a WIN needs there.
LOOKS = {4: 2.9, 6: 2.5, 8: 2.2, 10: 2.0}
FUTILITY = -0.07  # a pass-rate gap below this at a look before the last stops the study with no WIN
LOSE_Z = 2.5  # the z a pass-rate LOSE needs at the looks before the last; the last uses the 95% level
LAST_LOSE_Z = 1.96
LABELS = {"WIN": "WIN", "LOSE": "LOSE", "NONE": "no difference shown", "REFUSED": "no verdict"}
SPLIT_STRONG, SPLIT_WEAK = "defaults", "haiku-medium"  # the pair a task must split to count as telling models apart
# Names for builds whose rows predate `plugin_version`: the `plugin_hash` of `plugins/model-router` at a release tag.
# A name here wins over the rows' `plugin_version`, which can lag the code a build holds.
_AT_7FD1 = "0.2.9's routing code at commit `7fd1f317`, where `plugin.json` still read 0.2.8.5"
PLUGIN_BUILDS = {"681fdbd5003be897": "version 0.2.0 at tag `v0.2.0`", "8a4f859f1282aecc": _AT_7FD1,
                 "b05261623c4066d4": _AT_7FD1}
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
    found, items there are and stray findings; None when no run has a score. A row from before scores has none."""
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


def stopped_by(r: dict) -> str | None:
    """What the harness stopped a run with, `timeout` or `budget`; a row from before `stopped_by` was written shows a
        timeout as a null exit code with no result, and the budget cap as its result subtype."""
    if "stopped_by" in r:
        return r["stopped_by"]
    if r.get("subtype") == run.BUDGET_STOP:
        return "budget"
    return "timeout" if "exit_code" in r and r["exit_code"] is None and r.get("subtype") is None else None


def _settle(r: dict) -> dict:
    """The row as it counts: a run the harness stopped is failed, whatever its files held."""
    how = stopped_by(r)
    return dict(r, passed=False, stopped_by=how) if how else r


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
    pass_ci: tuple  # 95% interval of the pass-rate gap, centred on `gap`
    cost_ci: tuple  # 95% interval of the cost-per-solved gap, shown but never tested
    gap: float  # the mean of the per-task pass-rate differences, router minus baseline, as observed
    sd: float  # the bootstrap's standard deviation of that mean
    cost: Optional[tuple]  # mean, standard error and degrees of freedom of the per-task log cost ratios, None with fewer than 2 tasks
    runs: int  # the fewest runs of any task on either side


def look(runs: int) -> Optional[tuple[int, float]]:
    """The last look reached at `runs` runs of each task per arm and the z it needs for a WIN, None before the first.
    Counts between two looks keep the earlier look's z, which is the stricter one."""
    reached = [n for n in LOOKS if n <= runs]
    return (max(reached), LOOKS[max(reached)]) if reached else None


def _log_cost_ratios(ours: list[dict], theirs: list[dict]) -> list[float]:
    """Per task, the log of the router's mean cost of a run over the baseline's; a task either side ran at no cost has none."""
    out = []
    for task in sorted({r["task"] for r in ours}):
        a, b = ([float(r["total_cost_usd"]) for r in side if r["task"] == task] for side in (ours, theirs))
        if a and b and sum(a) > 0 and sum(b) > 0:
            out.append(math.log((sum(a) / len(a)) / (sum(b) / len(b))))
    return out


def cost_test(ours: list[dict], theirs: list[dict]) -> Optional[tuple[float, float, int]]:
    """A paired test on the per-task log ratios of mean cost per run: their mean, its standard error (the sample
    standard deviation over the square root of the task count) and the degrees of freedom (tasks less one), for a t
    bound; None with fewer than 2 tasks."""
    logs = _log_cost_ratios(ours, theirs)
    if len(logs) < 2:
        return None
    mean = sum(logs) / len(logs)
    sd = math.sqrt(sum((x - mean) ** 2 for x in logs) / (len(logs) - 1))
    return mean, sd / math.sqrt(len(logs)), len(logs) - 1


def _paired(ours: list[dict], theirs: list[dict], rng: random.Random, draws: int) -> Paired:
    """The router's pass rate and cost per solved task minus a baseline's, paired by task. The pass-rate resample adds
        one solved and one failed cost-free run to each task's pool so a cell where every run passed still has spread
        (Agresti-Caffo); its draws are then moved so their mean is the observed mean of the per-task differences,
        which the added runs would otherwise pull toward zero."""
    tasks = sorted({r["task"] for r in ours})
    cells = [[([float(r["total_cost_usd"]) for r in side if r["task"] == t], [bool(r["passed"]) for r in side if r["task"] == t])
              for side in (ours, theirs)] for t in tasks]
    seen = float(sum(Fraction(sum(a[1]), len(a[1])) - Fraction(sum(b[1]), len(b[1])) for a, b in cells)) / len(tasks)
    rand, k = rng.random, len(tasks)
    rates, costs = [], []
    for _ in range(draws):
        sums, gap = [0.0, 0, 0.0, 0], 0.0
        for _ in range(k):
            for side, (cost, passed) in enumerate(cells[int(rand() * k)]):
                n = len(cost)
                for _ in range(n):
                    i = int(rand() * n)
                    sums[2 * side] += cost[i]
                    sums[2 * side + 1] += passed[i]
                # The pass rate draws n + 2 from the runs plus the added solved one (index n) and failed one.
                hits = 0
                for _ in range(n + 2):
                    i = int(rand() * (n + 2))
                    hits += passed[i] if i < n else i == n
                gap += hits / (n + 2) if side == 0 else -hits / (n + 2)
        rates.append(gap / k)
        a = sums[0] / sums[1] if sums[1] else math.inf
        b = sums[2] / sums[3] if sums[3] else math.inf
        costs.append(math.nan if math.isinf(a) and math.isinf(b) else a - b)
    mean = sum(rates) / len(rates)
    sd = math.sqrt(sum((x - mean) ** 2 for x in rates) / (len(rates) - 1)) if len(rates) > 1 else 0.0
    # Rounded so a bound on the margin itself can't land either side of it by float error.
    rates = [round(x - mean + seen, 12) for x in rates]
    runs = min(len(c[1]) for pair in cells for c in pair)
    return Paired(_interval(rates), _cost_interval(costs), seen, sd, cost_test(ours, theirs), runs)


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
    mine, yours = (Counter((r["task"], r.get("batch")) for r in side) for side in (ours, theirs))
    uneven = sorted((k for k in mine.keys() | yours.keys() if mine[k] != yours[k]), key=str)
    if uneven:
        (task, batch), more = uneven[0], len(uneven) - 1
        why.append(f"`{task}`" + (f" in batch `{batch}`" if batch else "") + f" ran {mine[uneven[0]]} times under "
                   f"`{name}` and {yours[uneven[0]]} under `{base}`" + (f", and {more} more task and batch pair(s) "
                                                                        "differ" if more else ""))
    # Rows of different wordings, a missing `prompt_shape` being its own, are never pooled or paired.
    for task in sorted({r["task"] for r in ours} & {r["task"] for r in theirs}):
        a, b = ({run.row_shape(r) for r in side if r["task"] == task} for side in (ours, theirs))
        if len(a) > 1 or len(b) > 1 or a != b:
            why.append(f"`{task}` has runs of more than one prompt shape or of different ones under `{name}` "
                       f"({', '.join(sorted(a))}) and `{base}` ({', '.join(sorted(b))}) (`prompt_shape`; none is a row "
                       "from before it was written)")
            break
    builds = {r.get("plugin_hash") for r in ours}
    if len(builds) > 1:
        why.append(f"`{name}`'s runs loaded {len(builds)} plugin builds (`plugin_hash`)")
    paid = rowfile.credentials(ours + theirs)
    if len(paid) > 1:
        why.append(f"the runs paid with {len(paid)} credentials (`auth`): {', '.join(f'`{a}`' for a in paid)}; they "
                   "price cache writes differently")
    # A task may have its own budget, but both sides must have run it at that one and on one Claude Code.
    for key, what in (("budget_usd", "budget"), ("claude_version", "Claude Code")):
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
    within the margin and the paired cost test's upper bound at that z (a t bound, tasks less one degrees of freedom)
    below zero. A LOSE comes at a look too, from the pass-rate bound or the exact pooled test, a screen for harm."""
    (p_lo, p_hi), (c_lo, c_hi) = p.pass_ci, p.cost_ci
    seen = (f"cost per solved task {_fmt(c_lo)} to {_fmt(c_hi)}, pass rate {p_lo * 100:+.0f} to {p_hi * 100:+.0f} "
            "points (95% intervals of the router's minus the baseline's)")
    if p.cost:
        seen += f"; cost per run {math.exp(p.cost[0]):.2f} times the baseline's, paired over the tasks"
    at = look(p.runs)
    if not at:
        return "NONE", (f"no look yet: the first is at {min(LOOKS)} runs of each task (this has {p.runs}); {seen}"), False
    n, z = at
    z_lose = LAST_LOSE_Z if n >= max(LOOKS) else LOSE_Z
    lower, upper = p.gap - z * p.sd, p.gap + z_lose * p.sd
    reach = _t_bound(z, p.cost[2]) if p.cost else None
    cheaper = p.cost is not None and p.cost[0] + reach * p.cost[1] < 0
    dearer = p.cost is not None and p.cost[0] - _t_bound(z_lose, p.cost[2]) * p.cost[1] > 0
    behind = _lower_p(*solved)
    if upper < 0 or behind < ALPHA:
        return "LOSE", (f"pass rate behind beyond noise at look {n}: solved {solved[0]} of {solved[1]} runs against "
                        f"{solved[2]} of {solved[3]} (exact one-sided p = {behind:.3f}); {seen}"), True
    if dearer and upper < MARGIN:
        return "LOSE", (f"dearer per run beyond noise at look {n}, pass rate shown under {MARGIN_TEXT} ahead; "
                        f"{seen}"), True
    if n < max(LOOKS) and p.runs == n and p.gap < FUTILITY:
        return "NONE", (f"futility stop at {n} runs of each task: the pass rate is {abs(p.gap) * 100:.0f} points "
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
    reach = min(Counter(r["task"] for r in ours).values())
    steps = [k for k in LOOKS if k <= reach] or [None]
    for k in steps:
        o, t = (ours, theirs) if k is None else (_first_runs(ours, k), _first_runs(theirs, k))
        paired = _paired(o, t, random.Random(f"{seed}/{k}"), draws)
        solved = tuple(x for side in (o, t) for x in (sum(bool(r["passed"]) for r in side), len(side)))
        code, reason, stop = _at(paired, solved)
        if stop:
            break
    if k is not None and k < reach:
        reason += f"; read at look {k}, on the first {k} of {reach} runs of each task"
    return code, reason, paired


def _gap(share: float) -> str:
    """A pass-rate gap in points, with a decimal (rounded up) where whole points would read as the margin itself."""
    points = abs(share) * 100
    return f"{points:.0f}" if f"{points:.0f}" != f"{MARGIN * 100:.0f}" else f"{math.ceil(points * 10 - 1e-9) / 10:.1f}"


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


def splitting_tasks(runs: list[dict]) -> list[str] | None:
    """The tasks that tell two models apart, `SPLIT_STRONG` solving at least 2 of every 3 runs and `SPLIT_WEAK` at most
        1 of 3 (a reading rule, not a significance test); None when either configuration has no runs."""
    def solved(task: str, config: str) -> tuple[int, int]:
        ok = [bool(r["passed"]) for r in runs if r["task"] == task and r["config"] == config]
        return sum(ok), len(ok)
    if not any(r["config"] == SPLIT_STRONG for r in runs) or not any(r["config"] == SPLIT_WEAK for r in runs):
        return None
    out = []
    for task in sorted({r["task"] for r in runs}):
        (s, sn), (w, wn) = solved(task, SPLIT_STRONG), solved(task, SPLIT_WEAK)
        if sn and wn and 3 * s >= 2 * sn and 3 * w <= wn:
            out.append(task)
    return out


def _quality(cells: dict, runs: list[dict]) -> dict:
    """Whether a class's tasks tell models apart: when `haiku-medium` can't be told from `defaults` by an exact one-sided
    test, the class is `saturated` and an equal pass rate there says nothing."""
    weak, strong = SPLIT_WEAK, SPLIT_STRONG
    out = {"saturated": None, "splits": splitting_tasks(runs)}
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
                                                    "can't tell models apart"}
    return {**out, "saturated": False, "reason": f"{seen}, so `{weak}` solved fewer and these tasks tell models apart"}


def _wall(router: str, by: dict[str, list[dict]], verdicts: dict) -> str:
    """The median wall time a run of the router and of each baseline it was judged against, and which are faster."""
    def median(runs: list[dict]) -> float | None:
        secs = [r["wall_ms"] / 1000 for r in runs if isinstance(r.get("wall_ms"), (int, float))]
        return percentile(secs, 0.5) if secs else None
    mine, theirs = median(by[router]), {b: median(by[b]) for b in sorted(verdicts)}
    if mine is None:
        return "wall time not recorded, and the verdict does not weigh it"
    told = [f"`{b}` {s:.0f} s" for b, s in theirs.items() if s is not None]
    # Compared as printed, so two medians that read the same are never called slower.
    slower = [f"`{b}`" for b, s in theirs.items() if s is not None and round(mine) > round(s)]
    return (f"median wall time a run `{router}` {mine:.0f} s, " + ", ".join(told) + f"; `{router}` is "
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
    return {"class": cls, "configs": cells, "verdicts": verdicts, "status": status, "rank": rank,
            "reason": "no router or baseline runs" if not verdicts else
            f"{_verdict_text(verdicts)}; {_wall(router, by, verdicts)}",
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
        lines.append(f"| {row['class']} | " + " | ".join(cells) + f" | {row['rank'] or 'n/a'} | {LABELS[row['status']]} |")
    return [*lines, "", *[f"- {row['class']}: {row['reason']}." for row in summary]]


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
        groups.setdefault(r.get("main_model") or "unknown", []).append(r)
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
        split = ("" if q["splits"] is None else
                 f" Tasks that split `{SPLIT_STRONG}` from `{SPLIT_WEAK}`: " + (", ".join(f"`{t}`" for t in q["splits"]) or "none") + ".")
        lines.append(f"- {row['class']}: {tag}, {q['reason']}.{split}")
    return lines


CACHE_FIELDS = ("cache_read_tokens", "cache_write_tokens", "fresh_input_tokens")


def _cache_told(rows: list[dict]) -> list[dict]:
    """The rows that record all three cache counts; a row without them (an older harness's) is never read as zero."""
    return [r for r in rows if all(isinstance(r.get(k), (int, float)) for k in CACHE_FIELDS)]


def _cache_share(rows: list[dict]) -> float | None:
    """Cache reads over all input tokens, which are input plus cache reads plus cache writes, over the rows that record them."""
    told = _cache_told(rows)
    total = sum(r[k] for r in told for k in CACHE_FIELDS)
    return sum(r["cache_read_tokens"] for r in told) / total if total else None


def _metric_text(cell: list[dict], routed: bool) -> str:
    secs = [r["wall_ms"] / 1000 for r in cell if isinstance(r.get("wall_ms"), (int, float))]
    parts = [f"p50 {percentile(secs, 0.5):.0f} s, p90 {percentile(secs, 0.9):.0f} s"
             + (f" ({len(secs)} of {len(cell)} runs)" if len(secs) < len(cell) else "") if secs else "latency n/a"]
    share, told = _cache_share(cell), len(_cache_told(cell))
    parts.append("cache n/a" if share is None else f"cache {share:.0%}"
                 + (f" ({told} of {len(cell)} runs)" if told < len(cell) else ""))
    parts.append("Bash denied in {} of {}".format(*bash_denials(cell)))
    told = [r for r in cell if isinstance(r.get("agent_calls"), list)]
    calls = [c for r in told for c in r["agent_calls"] if isinstance(c, dict)]
    parts.append(f"model named on {sum(bool(c.get('named_model')) for c in calls)} of {len(calls)} Agent calls and "
                 f"effort on {sum(bool(c.get('named_effort')) for c in calls)}"
                 + (f" ({len(told)} of {len(cell)} runs)" if len(told) < len(cell) else "") if told else "named n/a")
    # A redo starts the same agent type again; a worker plus a verifier is two types, not a redo.
    redo = [max(r["agents_started"].values(), default=0) for r in cell
            if r.get("shape") == "redo" and isinstance(r.get("agents_started"), dict)]
    if redo:
        parts.append(f"redo {sum(n > 1 for n in redo)} of {len(redo)} runs")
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
    # A row counts its redos, and one written before the router's 0.3.0 has them on each spawn, where a redo with no run on
    # record climbs from the level it would get unmarked, which never ran.
    counted = [r for r in known if r.get("redos") is not None]
    spawns = [s for r in known if r.get("redos") is None for s in r["routed"] if "escalated_from" in s]
    redone = sum(r["redos"] for r in counted) + sum(bool(s["escalated_from"]) and s.get("on_record") is not False for s in spawns)
    told = len(spawns) + sum(len(r["routed"]) for r in counted)
    parts.append(f"escalated {redone} of {told} spawns" if told else "escalation n/a")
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
    wait = row.get("wakeup_wait_ms")
    return wait if isinstance(wait, (int, float)) and not isinstance(wait, bool) else 0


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


def fisher_exact(a: int, n: int, b: int, m: int) -> float:
    """The two-sided exact p of `a` of `n` against `b` of `m`: the chance, with the total fixed, of a split no likelier
    than the one seen."""
    total = a + b

    def odds(x: int) -> int:
        return math.comb(n, x) * math.comb(m, total - x)

    seen = odds(a)
    return min(1.0, sum(odds(x) for x in range(max(0, total - m), min(n, total) + 1) if odds(x) <= seen)
               / math.comb(n + m, total))


def sign_test(slower: int, n: int) -> float:
    """The two-sided exact p of `slower` of `n` tasks slower, where each is as likely as not."""
    tail = sum(math.comb(n, k) for k in range(max(slower, n - slower), n + 1)) / 2 ** n
    return min(1.0, 2 * tail) if n else 1.0


def wall_interval(mine: list[dict], theirs: list[dict], bare: bool, rng: random.Random,
                  draws: int = DRAWS) -> tuple[float, float] | None:
    """The 95% interval of the summed wall time in `mine` over `theirs`: each draw takes the tasks with replacement,
    then each drawn task's runs in both, as the verdict rule's resample does."""
    tasks = sorted({r["task"] for r in mine} & {r["task"] for r in theirs})
    if not tasks:
        return None
    ours = {t: [_seconds(r, bare) for r in mine if r["task"] == t] for t in tasks}
    base = {t: [_seconds(r, bare) for r in theirs if r["task"] == t] for t in tasks}
    rand, ratios = rng.random, []
    for _ in range(draws):
        a = b = 0.0
        for _ in tasks:
            task = tasks[int(rand() * len(tasks))]
            a += sum(ours[task][int(rand() * len(ours[task]))] for _ in ours[task])
            b += sum(base[task][int(rand() * len(base[task]))] for _ in base[task])
        if b > 0:
            ratios.append(a / b)
    return _interval(ratios) if ratios else None


def _wall_noise(pairs: list[tuple[str, list[dict], list[dict]]]) -> list[str]:
    """How far each configuration's wall time against the baseline's is from noise: the summed ratio's interval and a
    sign test on the tasks slower, with and without the wakeup waits."""
    rows = []
    for config, mine, theirs in pairs:
        cells = []
        for bare in (False, True):
            span = wall_interval(mine, theirs, bare, random.Random(f"wall/{config}/{bare}"))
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
            f"under `{SPLIT_STRONG}`, ties left out. A ratio whose interval holds 1 is within noise.", "",
            f"| Configuration | Times `{SPLIT_STRONG}`, 95% interval | Without the waits | Tasks slower | Without the waits |",
            "| :- | :- | :- | :- | :- |", *rows]


def _wall_time(rows: list[dict], configs: list[str]) -> list[str]:
    """Each configuration's wall time against the baseline's, with and without the time its runs sat waiting on a
    wakeup they had set, then the runs that waited."""
    timed = [r for r in rows if isinstance(r.get("wall_ms"), (int, float))]
    base = [r for r in timed if r["config"] == SPLIT_STRONG]
    if not base:
        return []

    def ratio(a: float, b: float) -> str:
        return f"{a / b:.2f}" if b > 0 else "n/a"

    lines = [
        "### Wall time", "",
        "Wall time is the runner's clock around each run's `claude` process (`wall_ms`). A wakeup is Claude Code's "
        "`ScheduleWakeup` tool, which resumes the session later. A headless session doesn't "
        "exit while a `ScheduleWakeup` it set is still pending. So a run that set one while its agents worked, then "
        "answered without cancelling it, sat idle until it fired. `wakeup_wait_ms` is that idle time. It runs from "
        "the last entry any of the run's transcripts wrote to the wakeup's prompt, or to the end of a run the time "
        "limit stopped with the wakeup still pending. It counts only when the session and every subagent had ended "
        "their turn. A row with no `wakeup_wait_ms` counts in full.", "",
        f"Each configuration is set against `{SPLIT_STRONG}` over the tasks both ran. Times `{SPLIT_STRONG}` divides "
        "the summed wall times. The median task ratio divides each task's median run by its median run under "
        f"`{SPLIT_STRONG}`, then takes the median over the tasks.", "",
        f"| Configuration | Runs | Wall time | Times `{SPLIT_STRONG}` | Wakeup waits | Without them | Times "
        f"`{SPLIT_STRONG}` | Median task ratio | Without the waits |",
        "| :- | -: | -: | -: | :- | -: | -: | -: | -: |"]
    waited, held_runs, pairs = [], {}, []
    for config in configs:
        mine = [r for r in timed if r["config"] == config and r["task"] in {b["task"] for b in base}]
        theirs = [r for r in base if r["task"] in {m["task"] for m in mine}]
        if not mine:
            continue
        total, bare = sum(map(_seconds, mine)), sum(_seconds(r, True) for r in mine)
        their_total, their_bare = sum(map(_seconds, theirs)), sum(_seconds(r, True) for r in theirs)
        held = sorted((r for r in mine if _waited(r) > 0), key=lambda r: -_waited(r))
        unknown = sum(not isinstance(r.get("wakeup_wait_ms"), (int, float)) for r in mine)
        cell = f"{sum(map(_waited, held)) / 1000:,.0f} s in {len(held)} run{'s' * (len(held) != 1)}" if held else "none"
        cell += f", {unknown} run{'s' * (unknown != 1)} not recorded" if unknown else ""
        by_task = [task_ratio(mine, theirs, without) for without in (False, True)]
        lines.append(f"| `{config}` | {len(mine)} | {total:,.0f} s | {ratio(total, their_total)} | {cell} | {bare:,.0f} s "
                     f"| {ratio(bare, their_bare)} | "
                     + " | ".join("n/a" if r is None else f"{r:.2f}" for r in by_task) + " |")
        waited += [(config, r) for r in held]
        held_runs[config] = (len(held), len(mine), mine, theirs)
        if config != SPLIT_STRONG:
            pairs.append((config, mine, theirs))
    lines += _wall_noise(pairs)
    lines += _wakeup_notes(held_runs)
    if waited:
        lines += ["", "Runs that waited on a wakeup, the longest wait first in each configuration:", "",
                  "| Configuration | Task | Batch | Wait | Wall time |", "| :- | :- | :- | -: | -: |",
                  *[f"| `{config}` | `{r['task']}` | {r.get('batch') or '?'} | {_waited(r) / 1000:,.0f} s | "
                    f"{_seconds(r):,.0f} s |" for config, r in waited]]
    return [*lines, ""]


def _wakeups_set(rows: list[dict]) -> tuple[int, int, int]:
    """Of the rows that record it: how many, how many set a wakeup, and how many of those cancelled one before it fired."""
    known = [r for r in rows if isinstance(r.get("wakeups_set"), int) and not isinstance(r["wakeups_set"], bool)]
    made = [r for r in known if r["wakeups_set"] > 0]
    return len(known), len(made), sum(bool(r.get("wakeups_cancelled")) for r in made)


def _wakeup_notes(held_runs: dict) -> list[str]:
    """Which arm sat on a wakeup, and how far one task moves the median task ratio, for the router against the baseline."""
    if "plugin" not in held_runs:
        return []
    held, runs, mine, theirs = held_runs["plugin"]
    base_held = sum(_waited(r) > 0 for r in theirs)
    text = (f"The `plugin` arm had {held} of {runs} runs wait on a wakeup against {base_held} of {len(theirs)} under "
            f"`{SPLIT_STRONG}` (Fisher exact p = {fisher_exact(held, runs, base_held, len(theirs)):.2f}).")
    (of, kept, stopped), (their_of, their_kept, their_stopped) = _wakeups_set(mine), _wakeups_set(theirs)
    if of and their_of:
        text += (f" Counting runs that set a wakeup at all, it was {kept} of {of} `plugin` runs against {their_kept} of "
                 f"{their_of} (p = {fisher_exact(kept, of, their_kept, their_of):.2f}).")
    if kept and their_kept:
        text += (f" Of the runs that set one, `plugin` cancelled {stopped} of {kept} before it fired and `{SPLIT_STRONG}` "
                 f"{their_stopped} of {their_kept} (p = {fisher_exact(stopped, kept, their_stopped, their_kept):.2f}).")
        _, held_kept, held_stopped = _wakeups_set(held_runs["plugin-held"][2]) if "plugin-held" in held_runs else (0, 0, 0)
        if held_kept:
            text += (f" `plugin-held`, the same plugin with one routing patch, cancelled {held_stopped} of {held_kept}.")
        text += " That test was picked after seeing the data, so it is only a hint."
    spans = []
    for bare in (False, True):
        ratios = task_ratios(mine, theirs, bare)
        if len(ratios) > 1:
            lone = [_median(ratios[:i] + ratios[i + 1:]) for i in range(len(ratios))]
            spans.append((min(lone), max(lone)))
    if len(spans) == 2:
        text += (f" Leaving one task out moves the median task ratio of `plugin` to between {spans[0][0]:.2f} and "
                 f"{spans[0][1]:.2f} ({spans[1][0]:.2f} and {spans[1][1]:.2f} without the waits).")
    return ["", text]


def _beyond(rows: list[dict]) -> list[str]:
    """Per configuration, what the rows record beyond pass or fail: shipped tests the answer broke, the size of its
    change, and how its failures looked (silent: the tests the brief names pass; visible: they fail). A field a row
    from an earlier harness lacks is left out, never read as zero."""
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
            scoped = [d for d in sized if isinstance(d.get("outside_scope"), list)]
            parts.append(f"{sum(bool(d['outside_scope']) for d in scoped)} of {len(scoped)} runs touched a file "
                         "outside the task's scope" if scoped else "files outside the task's scope not measured (no task lists a scope)")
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
        body += [f"## Results: session model `{model}`" + (f" (`{model_id}`)" if model_id else ""), "",
                 f"Every run here had `{model}` as its session model"
                 + (f" (`--model`), which ran as `{model_id}`" if model_id else "") + f"; router: `{router}`.", "",
                 *_table(rows_here), ""]
        for name, more, more_every in extra:
            body += [f"Verdicts for `{name}`, by the same rule:", "",
                     *[f"- {row['class']}: {row['reason']}." for row in more + ([more_every] if more_every else [])], ""]
        extra_lines = _beyond(rows)
        order = list(dict.fromkeys(c for row in summary for c in row["configs"]))
        body += [*_quality_lines(rows_here), "", *_metrics(summary, rows, routers), "", *_wall_time(rows, order),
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
    """The rows of each file, refusing a row an older harness wrote (its fields can't be read the same way), an empty
    file, a row with no run number, config, pass or cost, a cost that is not a finite number of dollars, and a second
    row of one run of a task on the same revision, model and configuration."""
    found, seen = [], {}
    try:
        for p in sorted(paths):
            rows = rowfile.read(p, check_schema=True)
            if not rows:
                raise SystemExit(f"{p}: no rows; remove the file or run its round")
            numbers = [n for n, line in enumerate(Path(p).read_bytes().decode("utf-8-sig").splitlines(), 1) if line.strip()]
            for number, row in zip(numbers, rows):
                problem = _problem(row)
                if problem:
                    raise SystemExit(f"{p}:{number}: {problem}")
                if row.get("limited_reason") is None and (row.get("grade") or {}).get("verdict") != "stopped":
                    key = (row.get("main_model"), row["task"], row.get("task_revision", 1), row["config"], row["run"])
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


def _split(every: list[dict], tasks: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """The rows that count, each settled, then the rows on an earlier revision of their task, which aren't comparable
    with later runs of it, then the rows whose pass check broke or that the bench stopped before their check finished,
    which were neither solved nor failed."""
    counted, stale, unsettled = rowfile.split(every, tasks)
    return [_settle(r) for r in counted], stale, unsettled


def load(paths: list[Path]) -> Results:
    """Everything the page is built from, read once whatever the order and repeats of `paths`, and only from them: a
        row with a `limited_reason` is set aside. A row on the current revision that another check graded stops it,
        since the check changed without a raise of the task's revision."""
    files = sorted({p.resolve() for p in paths})
    tasks = run.load_tasks()
    configs = run.load_configs()
    every = _jsonl(files)
    aside = [row for row in every if row.get("limited_reason") is not None]
    rows, stale, unsettled = _split([row for row in every if row.get("limited_reason") is None], tasks)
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
            "`cache_write_tokens` and `fresh_input_tokens`, the whole run's, subagents and workflow agents included): "
            + "; ".join(parts) + ". It counts what a run reads back, its own reuse and any prefix an earlier run left in the cache: "
            "each run has its own work dir and config folder, but the account's prompt cache is warm across runs, so a "
            "run's cost depends on the runs before it.")


def _per_config(rows: list[dict]) -> str:
    """How many of `rows` each configuration had and what they cost, so one arm losing more runs shows."""
    return ", ".join(f"`{c}` {n} for ${sum(r.get('total_cost_usd') or 0 for r in rows if r['config'] == c):.2f}"
                     for c, n in sorted(Counter(r["config"] for r in rows).items()))


def _notes(results: Results) -> list[str]:
    """Page lines on runs set aside or on an earlier revision, and what the counted runs had and hit, by batch too."""
    rows, found = results.rows, results.aside
    own = {"plugin_not_loaded": "router run(s) are set aside, outside the results, because the plugin did not load: "
                                "the run's `system/init` event didn't list it or reported a plugin error "
                                "(https://code.claude.com/docs/en/headless)",
           "no_start": "run(s) are set aside, outside the results, because `claude` stopped before its stream began "
                       "(no `system/init` event and no result), as when the sandbox can't start",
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
        other = sum(r not in ("network", "limit", "api_error", "api_rejected") for r in reasons)
        parts += [f"{other} for a reason this page has no wording for (`limited_reason` on the row)"] * bool(other)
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
    by_config: dict[str, list[dict]] = {}
    for r in rows:
        by_config.setdefault(r["config"], []).append(r)
    caps = Counter(r["budget_usd"] for r in rows if r.get("budget_usd") is not None)
    if caps:
        lines.append("- Budget cap of a run (`--budget`, recorded as `budget_usd`): " + "; ".join(
            f"${cap:.2f} in {n} run{'s' * (n != 1)}" for cap, n in sorted(caps.items())) + ".")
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
    batches: dict[str, dict[str, int]] = {}
    for r in rows:
        batches.setdefault(r["config"], {}).setdefault(r.get("batch") or "?", 0)
        batches[r["config"]][r.get("batch") or "?"] += 1
    lines.append("- A verdict compares the router only with a baseline that ran each task the same number of times "
                 "in each batch, since pass rates and the prompt cache drift between batches. Batches, by "
                 "configuration: "
                 + "; ".join(f"`{c}` " + ", ".join(f"{b} ({n})" for b, n in sorted(batches[c].items()))
                             for c in sorted(batches)) + ".")
    ends = [(r, datetime.fromisoformat(r["started_at"]), datetime.fromisoformat(r["started_at"]) + timedelta(milliseconds=r["wall_ms"]))
            for r in rows if r.get("started_at") and isinstance(r.get("wall_ms"), (int, float))]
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
    inherit = Counter()
    # By the model each session model's name ran as, so an alias's own model is not read as another one.
    ran = {m: ran_as([r for r in rows if r.get("main_model") == m]) or m for m in {r.get("main_model") for r in rows}}
    for r in rows:
        if r["config"] == SPLIT_STRONG:
            for name, usage in r["models"].items():
                if name != ran[r.get("main_model")]:
                    inherit[(r["main_model"], name)] += usage.get("costUSD") or 0.0
    for (main_model, name), usd in sorted(inherit.items()):
        if not usd:
            continue
        every = sum(u.get("costUSD") or 0.0 for r in rows if r["config"] == SPLIT_STRONG and r.get("main_model") == main_model
                    for u in r["models"].values())
        who = sorted({a["agent"] for r in rows if r["config"] == SPLIT_STRONG and r.get("main_model") == main_model
                      for a in r.get("agent_calls") or [] if a.get("ran_on") == name})
        share = f"{usd / every:.0%}"
        share = f"Under 1% (${usd:.4f})" if share == "0%" else share
        lines.append(f"- `{SPLIT_STRONG}` on `{main_model}`: not every agent ran on the session model. {share} "
                     f"of that configuration's cost ran on `{name}`" + (f" ({', '.join(f'`{w}`' for w in who)})" if who else "")
                     + ", so it is not an all-session-model baseline there.")
    return lines


def _build_name(digest: str, rows: list[dict]) -> str:
    """PLUGIN_BUILDS' name for a build, else the plugin version its rows record."""
    if digest in PLUGIN_BUILDS:
        return PLUGIN_BUILDS[digest]
    versions = {v for r in rows if r.get("plugin_hash") == digest
                for v in [r.get("plugin_version")] if isinstance(v, str) and v}
    return f"version {versions.pop()}" if len(versions) == 1 else "an unnamed build"


def _builds_text(rows: list[dict], patched: frozenset[str]) -> str:
    """The plugin builds the router runs loaded. When a configuration with a `patch` ran, each build is named with the
    configurations that loaded it, so a patched copy's own `plugin_hash` doesn't read as another release."""
    builds = sorted({r["plugin_hash"] for r in rows if r.get("plugin_hash")})
    users = {h: sorted({r["config"] for r in rows if r.get("plugin_hash") == h}) for h in builds}
    if not any(set(names) & patched for names in users.values()):
        return (" The Model Router runs loaded " + ", ".join(f"{_build_name(h, rows)} (`plugin_hash` `{h}`)"
                                                           for h in builds) + ".") if builds else ""
    return "".join(f" The runs of {' and '.join(f'`{c}`' for c in users[h])} loaded {_build_name(h, rows)}"
                   + (f" with the `patch` from {'its entry' if len(users[h]) == 1 else 'their entries'} in "
                      "`bench/configs.json`" if set(users[h]) <= patched else "")
                   + f" (`plugin_hash` `{h}`)." for h in builds)


def _names(ids) -> str:
    """Ids as code, with commas and an `and` before the last."""
    ids = [f"`{i}`" for i in ids]
    return " and ".join([", ".join(ids[:-1]), ids[-1]] if len(ids) > 1 else ids)


def _regraded(results: Results) -> str | None:
    """What the page says of the runs regrade.py graded again: which checks were mended after them and what changed in
    each (its task.json's `revisions`), and each arm's solved runs before and now."""
    again = [r for r in results.rows if r.get("graded_before")]
    if not again:
        return None
    mended = {t["id"]: t for t in results.tasks if any(r["task"] == t["id"] for r in again)}
    shared: dict[str, list[str]] = {}  # a change and the tasks it was made to
    for name, task in mended.items():
        since = min(r["graded_before"]["task_revision"] for r in again if r["task"] == name)
        for n, text in sorted(task.get("revisions", {}).items(), key=lambda item: int(item[0])):
            for change in text.split("; ") if int(n) > since else []:
                shared.setdefault(change, []).append(name)
    changes: dict[tuple, list[str]] = {}
    for change, names in shared.items():
        changes.setdefault(tuple(names), []).append(change)
    listed = any("ALSO_REAL" in (t["dir"] / "check.py").read_text(encoding="utf-8") for t in mended.values())
    arms, lost = [], 0
    for config in sorted({r["config"] for r in results.rows}):
        verdicts = [(bool((r.get("graded_before") or r)["passed"]), bool(r["passed"])) for r in results.rows if r["config"] == config]
        arms.append(f"`{config}` {sum(was for was, _ in verdicts)} and {sum(now for _, now in verdicts)} "
                    f"({sum(was != now for was, now in verdicts)} changed)")
        lost += sum(was and not now for was, now in verdicts)
    several = len(mended) != 1
    return " ".join([
        f"**The check{'s' * several} of {len(mended)} task{'s' * several} had faults and {'were' if several else 'was'} mended "
        f"after these runs.** All {len(again)} runs of {'those tasks' if several else 'that task'}, in every arm, were then graded again "
        "from the work they left, and none was run again.",
        *[f"{_names(names)}: {'; '.join(texts)}." for names, texts in changes.items()],
        *(["The list of real defects a review may name this way was made with the stored answers in view."] if listed else []),
        f"Solved before and now: {', '.join(arms)}.",
        f"{lost or 'No'} run{'s' * (lost > 1)} went from solved to failed.",
        "Each raw line keeps its first grade in `graded_before`."])


def _page(results: Results, summary: list[dict]) -> dict:
    rows, files, tasks = results.rows, results.files, results.tasks
    read = [
        "## How to read it", "",
        "- A task counts as solved only when its pass check passes. A wrong answer is a failure, the router's too.",
        "- A run the harness stopped, by the timeout or by the budget cap (`--max-budget-usd`), counts as failed "
        "whatever its files held, the router's too; its raw line's `stopped_by` says which. There is no verdict "
        "against a baseline when its stopped runs decide it: counted as solved, they would give the router another "
        "verdict. The router's own stopped runs count against it and never withhold a verdict.",
        "- Cost per solved task is a configuration's total spend on a task class divided by the runs it solved, "
        "so failed runs count against it.",
        "- The cells show each configuration's own figures: exact 95% binomial (Clopper-Pearson) pass-rate "
        f"intervals, and 95% percentile bootstrap intervals of cost per solved task over runs ({DRAWS:,} resamples, each "
        "cell from a generator seeded by its session model, class and configuration). No verdict rests on them.",
        f"- Verdicts, one per baseline, by a rule fixed before any judged round. The router's runs and the baseline's are "
        f"paired by task. Each of {DRAWS:,} resamples draws the row's tasks with replacement, then each drawn task's "
        "runs with replacement, so the interval reflects how few tasks there are as well as how few runs. For the "
        "pass rate, each task's runs get one solved and one failed run added so a cell where every run passed "
        "still has spread, and the draws are then moved to the observed mean of the per-task differences, so the "
        f"added runs don't pull a gap toward zero. The non-inferiority margin is {MARGIN_TEXT} of pass rate. "
        "The cost test is a paired test on the per-task log ratios of the router's mean cost of a run to the "
        "baseline's. It takes their mean plus or minus a Student t bound times the standard error (the tasks less one "
        "degrees of freedom), at the one-sided tail the look's z has. Cost per solved task is shown beside "
        "it and not tested. A round is one run of every task under each arm, and the looks come after 4, 6, 8 and 10 "
        "runs of each task. The study is read group by group. At each look reached, in order, every number is "
        "computed on the first 4, 6, 8 or 10 runs of each task (in run order). The first look that gives a WIN, a "
        "LOSE or a futility stop decides. Runs past 10 are not read, and before the first look nothing is decided. "
        "Only the verdict reads the first runs: the cells, the rank and the saturation line count every run. "
        "WIN, at a look only: the lower "
        "bound of the router's pass rate minus the baseline's, at that look's z (2.9, 2.5, 2.2 and 2.0), is above "
        f"minus {MARGIN_TEXT}, and the upper bound of the cost test at the same z is below zero. The pass rate "
        "needs no other gate: a point estimate under the baseline's doesn't withhold a WIN the bounds allow. "
        "Futility, at the looks before the last: a pass-rate gap under minus 7 points stops the study with no WIN "
        "(\"no difference shown\"). LOSE: the router's pass rate is behind beyond noise (the upper bound of its pass "
        "rate minus the baseline's, at z 2.5 before the last look and 1.96 at it and after, is below "
        "zero, or, as a screen for harm outside the interval rule, an exact one-sided test at 5% of its solved runs "
        "against the baseline's, every run of the row pooled, on the same first runs, puts it behind, so it can call "
        "LOSE a gap the margin allows; both are read at the looks only), "
        "or its cost per run is above beyond noise (the lower bound of the cost test at that z) while the upper "
        f"bound of its pass rate minus the baseline's is below plus {MARGIN_TEXT}, the mirror of the WIN rule. A "
        "cost-per-solved bound that is n/a comes from resamples in which one side, or both, solved none of the runs "
        "drawn; it is shown as n/a and decides nothing. The cost test needs at least 2 tasks. "
        "Anything else is \"no difference shown\", which is not parity: a cost gap beyond noise that misses the "
        "pass-rate margin is in this group, and its line says the cost is cheaper or dearer beyond noise and which "
        "pass-rate bound missed. There is no verdict when the two "
        "didn't run each task the same number of times in each batch, since each side's cost is pooled over its runs and pass "
        f"rates drift between batches, when more than {DENIAL_SHARE:.0%} of either's runs had a Bash call denied, "
        "when the router's runs loaded more than one plugin build (`plugin_hash`), when the two ran a task at "
        "different budgets (`budget_usd`) or on different Claude Code versions (`claude_version`), when their runs "
        "paid with more than one credential (`auth`: an API key and a login token price cache writes differently), "
        "or when any of "
        "their runs ran from code with uncommitted changes (`bench_dirty`). A row "
        "is LOSE when any baseline beats the router, has no verdict when any comparison has none, is WIN only when "
        "it wins against every baseline, and is otherwise \"no difference shown\". A configuration marked `control` "
        "in `bench/configs.json` (a subagent model forced for the whole run) is read by the same rule and its line is "
        "printed as a reference, but it is no baseline: it sets no status and no rank. Rows with a different "
        "`prompt_shape` (a row without one is its own value) are never pooled or compared.",
        f"- Each table ends with an `{ALL}` row, judged the same way over every task in the table: the tasks of all "
        "its classes are paired and resampled together. A class with one task can't show the margin, so a plan "
        f"with a few tasks per class is judged on its `{ALL}` row.",
        f"- A row, the `{ALL}` row too, is saturated when an exact one-sided test (5%, at least {MIN_RUNS} runs of each) "
        f"doesn't show `{SPLIT_WEAK}` (every subagent on Haiku) solving fewer runs than `{SPLIT_STRONG}` (subagents on "
        "the session model). Then an equal pass rate says nothing about quality: the tasks can't tell a small model "
        "from a strong one. Runs on an earlier revision of a task are left out of every table. A run on a "
        "task's current revision that a check other than today's graded stops the page from being built, since the "
        "check changed without a raise of the revision.",
        "- Rank is the router's place among the baselines by cost per solved task, 1 being cheapest, and n/a on a "
        f"row with no verdict. On the `{ALL}` row each baseline counts over the tasks it shared with the router. A "
        "configuration that solved none of the row's runs counts as the dearest. A router "
        "variant (another configuration that loads the plugin) has its own column but is never a baseline.",
        "- Run metrics, per class and configuration: p50 and p90 are nearest-rank percentiles of each run's wall "
        "time (`wall_ms`, the runner's clock around the `claude` process). Cache is cache-read tokens over all input tokens, which are input plus cache reads "
        "plus cache writes (https://platform.claude.com/docs/en/build-with-claude/prompt-caching.md), summed over "
        "every model that ran. Bash denied counts the runs whose result lists a denied Bash call. Model named counts "
        "the Agent calls in the runs' streams that set their own `model`, and effort the ones that set `effort` "
        "(`agent_calls`, which also holds the model each call's first message ran on). Under Model Router the two can "
        "differ: it names a model for a call that names none, and holds a named one inside your limits and "
        "the session's model. Redo, for a task with the redo shape, "
        "counts the runs that started one agent type twice or more (`agents_started`). It is an estimate: a second "
        "agent of that type that only ran the check counts too, and work sent back as a message to the same "
        "subagent doesn't. For a router "
        "configuration, accuracy by level is the pass rate of the runs whose spawns all got one level, grouped by "
        "that level; the cell says how many runs it left out. Escalated counts the spawns the router started above a run "
        "they redo, over the spawns it says so for. Both come from what the router kept of the run (`routed` and "
        "`redos`, or in an older row each spawn's `escalated_from`), and n/a means no run in the cell has it.", ""]
    commands = [
        "```bash",
        "python3 bench/run.py --tasks <ids> --configs <ids> --runs <n> --budget <usd> --max-total <usd> "
        "--out bench/results/<name>.jsonl",
        "python3 bench/analyze.py bench/results/*.jsonl --out docs/BENCHMARKS.md",
        "```", ""]
    if not rows:
        return {"header": "# Benchmarks\n\nCost and quality of Model Router against Claude Code without it. "
                          "No round has been recorded yet.",
                "body": "\n".join([*read, "## Configurations", "",
                                   *[f"- `{c['id']}`: {c['description']}" for c in results.configs], "",
                                   "## Commands", "", *commands])}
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
        paid.setdefault(r.get("main_model") or "unknown", Counter())[r.get("auth")] += 1
        prompts.setdefault(r["config"], Counter())[run.row_settings(r)["prompt"]] += 1
    shapes = {r.get("shape", "single") for r in rows}
    uncovered = [name for shape, name in (("fanout", "fan-out"), ("plan-build", "plan-then-build"), ("redo", "redo"),
                                          ("workflow", "workflow")) if shape not in shapes]
    saturated = sum(bool(row["quality"]["saturated"]) for row in summary)
    every = [row for row in summary if row["class"] == ALL]
    counted = sorted({r["task"] for r in rows})
    brief = {t["id"]: t for t in tasks}
    header = "\n".join([
        "# Benchmarks", "",
        f"Cost and quality of Model Router against Claude Code without it. {len(rows)} runs, "
        f"${total:.2f} at list price, on {dates[0]}" + (f" to {dates[-1]}" if dates[-1] != dates[0] else "") + "."
        + _builds_text(rows, frozenset(c["id"] for c in results.configs if c.get("patch"))),
        "",
        "No row here has a verdict against any baseline: the runs can't support one (each row's line says why). "
        "Claim nothing from them beyond what the raw data shows."
        if summary and all(row["status"] == "REFUSED" for row in summary) else
        "Claim \"cheaper\" only against a baseline the router has a WIN against, and link its raw data.",
        *(["", regraded] if (regraded := _regraded(results)) else []),
        *(["", f"{saturated} of {len(summary)} rows below are saturated ({sum(bool(r['quality']['saturated']) for r in every)} "
              f"of {len(every)} `{ALL}` rows): on their tasks the cheapest forced baseline, `{SPLIT_WEAK}` (every subagent "
              f"on Haiku), wasn't shown to solve fewer runs than `{SPLIT_STRONG}` (subagents on the session model), so "
              "an equal pass rate there says nothing about quality."] if saturated else []),
    ])
    body = "\n".join([
        *read,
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
        "- Prompt, by configuration, as each run's `prompt` records it (a row without one got the delegating prompt, "
        "the only one there was): " + "; ".join(
            f"`{c}` " + ("rows disagree: " if len(counts) > 1 else "") + ", ".join(
                f"{PROMPTS.get(p, 'a prompt this page has no wording for')} (`{p}`) in {n} run{'s' * (n != 1)}"
                for p, n in sorted(counts.items(), key=lambda kv: str(kv[0])))
            for c, counts in sorted(prompts.items())) + ". "
        "`delegate` has the session coordinate: it hands the reading, editing and checking to subagents, as many as "
        "the work needs, and checks what they return before it answers (`coordinate` in `run.SHAPES`), so the "
        "subagents' model is what the configuration changes. A row without `prompt_shape` was told to hand the task "
        "to one subagent and relay its answer. A task with a `shape` in its task.json gets another delegating prompt "
        "(`run.SHAPES`): `redo` runs the check the brief names and sends the work back, `fanout` gives each question "
        "its own subagent, all started at once, `plan-build` hands out the steps in order, and `workflow` has the "
        "session write a script of stages and run it with the Workflow tool. `plain` sends the task's brief alone, "
        "with no instruction about delegating, whatever the task's shape. A `workflow` task adds `Workflow` and "
        "`Read(./**)` to `--allowedTools` whatever the prompt. Each row records its `shape`. An agent-team shape "
        "can't run: a headless or Agent SDK session never starts teammates "
        "(https://code.claude.com/docs/en/agent-teams.md).",
        "- Each run starts in a fresh copy of the task's files, outside any repository, with a Claude Code config "
        "folder of its own inside that copy (`CLAUDE_CONFIG_DIR`, with `CLAUDE_CODE_PROJECT_DIR_NAME=run`; "
        "https://code.claude.com/docs/en/env-vars), so `~/.claude.json`, user settings, plugins and transcripts "
        "never come from the machine's own. It runs with `--output-format stream-json --verbose`, "
        "`--setting-sources project`, `--strict-mcp-config`, `--permission-mode dontAsk`, `--allowedTools` "
        + ", ".join(f"`{t}`" for t in run.TOOLS) + " (so the file tools read and edit only the work dir; `./` follows a Bash `cd`, so each such rule is written as `//<work dir>/**`, in the path as given and as resolved, plus `Read` on the run's own temp folder, `<scratch>/claude-<uid>`, where its sandboxed commands write), and one "
        "`--settings` JSON that runs Bash in the OS sandbox "
        "with `sandbox.enabled`, `sandbox.autoAllowBashIfSandboxed`, `sandbox.allowUnsandboxedCommands: false` "
        "and `sandbox.failIfUnavailable`, plus `sandbox.credentials` deny entries for credential folders and for "
        "every secret variable in the environment, and `sandbox.filesystem.denyRead` entries for every place known "
        "to hold the reference answers or graded runs: this checkout, the main checkout and its git data, every "
        "worktree, Claude Code's shared temp folder, the results folder, `--keep` and the folder that holds every "
        "run's scratch copy, with `allowRead` for the run's own (https://code.claude.com/docs/en/sandboxing). "
        "`CLAUDE_CODE_TMPDIR` is the run's scratch copy, so its sandboxed commands get a temp folder of their own. "
        "`permissions.deny` rules `Read(//<path>/**)` and `Edit(//<path>/**)` keep the file tools out of the same "
        "places but the folder of scratch copies, which holds the run's own, since no rule re-opens a denied path "
        "(https://code.claude.com/docs/en/permissions). "
        "`CLAUDE_CODE_DISABLE_CLAUDE_MDS=1` and `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` are set. Every inherited "
        "`CLAUDE_CODE_*`, `CLAUDECODE` and `CLAUDE_PLUGIN_*` variable is dropped except the provider switches "
        "(`CLAUDE_CODE_USE_*`) and `CLAUDE_CODE_OAUTH_TOKEN`, so `CLAUDE_CODE_SUBAGENT_MODEL`, "
        "`CLAUDE_CODE_SUBAGENT_MODEL_FORCE` and the effort variables are set only by a configuration; so are "
        "`PWD` and `OLDPWD`. Unless a provider switch is on, `ANTHROPIC_MODEL`, `ANTHROPIC_DEFAULT_*`, "
        "`ANTHROPIC_SMALL_FAST_MODEL`, `ANTHROPIC_BETAS`, `ANTHROPIC_CUSTOM_HEADERS`, "
        "`ANTHROPIC_CUSTOM_MODEL_OPTION*`, `DISABLE_PROMPT_CACHING*` and `MAX_THINKING_TOKENS` are dropped as well, "
        "so a model pin, beta, header, caching or thinking setting in the shell steers no run. `ANTHROPIC_BASE_URL` "
        "is kept, so a run through a gateway still goes to it. "
        "Managed settings still load from the machine. Each raw line lists the managed "
        "settings files and the macOS plist it found in `managed_settings`, but server-managed settings, which "
        "claude.ai sends to an eligible login, and the Windows registry policy can't be seen that way, so an "
        "empty list doesn't prove no policy applied (https://code.claude.com/docs/en/managed-settings.md). Only a "
        "router configuration passes `--plugin-dir`, from a copy of `plugins/model-router` made once when the "
        "batch starts. Each raw line records the hash of the plugin "
        "it loaded in `plugin_hash`, null with no plugin.",
        "- The router keeps state (model health and its counts) inside the run's own "
        "config folder, so every router run starts from an empty one and its data goes when the scratch copy does.",
        "- Sessions are saved in the run's own config folder, as Claude Code saves them by default, so the "
        "router's Stop check can read the transcripts and see a test run, the subagents' included. They go with "
        "the scratch copy. A run that failed or had a denied tool call keeps them in `transcripts/` beside its "
        "results file, its raw line naming the folder in `transcripts`.",
        "- Cost is Claude Code's `total_cost_usd`, which includes subagents and is a client-side estimate at list "
        "price, not a bill (https://code.claude.com/docs/en/agent-sdk/cost-tracking.md). A run with no result (a "
        "timeout, an interrupt, SIGTERM or a crash) is priced from its saved transcripts at list price, each message once, or charged the "
        "whole budget when they hold no usage or a model with no price; `cost_source` says which. Every run is "
        "capped with "
        "`--max-budget-usd`, which a run can pass by up to the cost of one response plus anything that subagents "
        "still running at that moment spend before they stop "
        "(https://code.claude.com/docs/en/agent-sdk/agent-loop.md#budget-headroom). The runner starts a run only "
        "with room for twice its cap under the total, which is a margin, not a bound.",
        "- The runner shuffles the run order with a seed each raw line records (`order_seed`), so no configuration "
        "always runs first or at one time of day.", "",
        "## Task set", "",
        f"The tables count runs of these {len(counted)} tasks:", "",
        *[f"- `{t}` ({brief[t]['class']}): {brief[t]['brief']}" if t in brief else
          f"- `{t}` ({next(r['class'] for r in rows if r['task'] == t)})" for t in counted], "",
        "Defined under `bench/tasks/` with no counted run: "
        + (", ".join(f"`{t['id']}`" for t in tasks if t["id"] not in counted) or "none") + ".", "",
        "Each task's files and pass check are under `bench/tasks/<id>/`. Each check fails on the files as shipped "
        "and passes on a reference answer (`tests/test_bench.py`). A check runs in the OS sandbox a run's own "
        "commands get, with no network, the credential files unreadable and writes only to its scratch folder, "
        "where one can start; each raw line's `grade.sandbox` names it, and is null where none could.", "",
        "## Raw data and commands", "",
        *[f"- [`bench/results/{f.name}`](../bench/results/{f.name})" for f in files], "",
        *commands,
        "Defined in `bench/configs.json` but not run here: "
        + (", ".join(f"`{c['id']}`" for c in results.configs if c["id"] not in used) or "none") + ".", "",
        "Not covered yet: "
        + (f"the {' and '.join([', '.join(uncovered[:-1]), uncovered[-1]] if len(uncovered) > 1 else uncovered)} "
           f"shape{'s' * (len(uncovered) > 1)}; " if uncovered else "")
        + "a prompt cache held cold on purpose, since the account's cache is warm across runs, or held warm for the "
        "prompts of subagents and for a run that starts more than about five minutes after the request before it; and "
        "router overhead per spawn and per turn.",
    ])
    return {"header": header, "body": body}


def build_page(results: Results, router: str | None = None, current: str | None = None) -> str:
    parts = sessions(results, router)
    summary = [row for part in parts for row in part[2] + ([part[3]] if part[3] else [])]
    kept = bool(current and current.startswith(HEAD_START) and HEAD_END in current)
    head = current.split(HEAD_END, 1)[0] + HEAD_END if kept else ""
    page = head + render_sessions(parts, _page(results, summary), results.routers)
    return page


def check(results: Results, out: Path, current: str | None, router: str | None = None) -> list[str]:
    """Why `out`, whose text is `current`, doesn't match the results."""
    return [f"{out}: out of date, run python3 bench/analyze.py bench/results/*.jsonl --out {out}"] \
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
        # As text, so a checkout that turned the page's line endings to CRLF still matches.
        current = args.out.read_text(encoding="utf-8") if args.out.is_file() else None
    except (OSError, UnicodeDecodeError):
        current = None
    # A shell passes a pattern that matched no file as it is.
    results = load([Path(p) for arg in args.results for p in (glob.glob(arg) or ([] if re.search(r"[*?[]", arg) else [arg]))])
    if not args.check:
        # Bytes, so Windows text mode doesn't turn the page's line endings to CRLF.
        args.out.write_bytes(build_page(results, args.router, current).encode("utf-8"))
        return 0
    problems = check(results, args.out, current, args.router)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
