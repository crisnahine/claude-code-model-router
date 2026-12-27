"""The rules of RULES.md as code: the ranges of the reading, what stops a side in a trial, and what a proof's claims need. Standard library alone.
_beta, _cdf, quantile, limits and most are those of bench/everyday/rule.py, letter by letter. Everywhere a unit is a run of a task, and a conversation is one unit: its share is
how many of its prompts it solved. A task's blocks are [{side: row}], one for each round."""
import functools, math

import conf


def _beta(a, b, x):  # the continued fraction of the incomplete beta function
    c, d = 1.0, 1 / (1 - (a + b) * x / (a + 1))
    h = d
    for m in range(1, 300):
        for n in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d, c = 1 / (1 + n * d), 1 + n / c
            h *= d * c
        if abs(d * c - 1) < 1e-12:
            break
    return h


def _cdf(t, df):
    x = df / (df + t * t)
    a, b = df / 2, .5
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)) if 0 < x < 1 else 0
    tail = (front * _beta(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - front * _beta(b, a, 1 - x) / b) / 2
    return 1 - tail


@functools.lru_cache(maxsize=None)
def quantile(df: int, p: float = .975) -> float:
    lo, hi = 0.0, 100.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _cdf(mid, df) < p else (lo, mid)
    return (lo + hi) / 2


def limits(values: list) -> tuple:
    """The mean and its two one-sided 97.5% limits, by Student's t over the tasks."""
    n = len(values)
    mean = sum(values) / n
    err = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1) / n) * quantile(n - 1)
    return mean, mean - err, mean + err


@functools.lru_cache(maxsize=None)
def most(hits: int, of: int, p: float = .975) -> float:
    """The exact (Clopper-Pearson) upper limit of a share."""
    if hits >= of:
        return 1.0
    lo, hi = hits / of, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        below = sum(math.comb(of, k) * mid ** k * (1 - mid) ** (of - k) for k in range(hits + 1))
        lo, hi = (mid, hi) if below > 1 - p else (lo, mid)
    return hi


def span(shares: list) -> tuple:
    """The mean share of some runs and its 95% range, by Clopper-Pearson with a run as one trial. That is the exact range where a run is solved or not. A conversation that solved a
    part of its prompts counts as that part of a trial, and each limit is taken from the whole number beyond it, so the range is never too narrow for that."""
    n, hits = len(shares), sum(shares)
    return hits / n, 1 - most(n - math.floor(hits + 1e-9), n), most(math.ceil(hits - 1e-9), n)


def difference(tasks: list) -> tuple:
    """`tasks` has (shares of a, shares of b) for each task, block by block. The mean over the tasks of b's share less a's, and its 95% range: on each side the wider of two limits, one
    by Student's t over the tasks, where failures sit on a few of them, and one exact over the blocks, where there are hardly any (bench/everyday has it for its one side)."""
    a, b = [x for t in tasks for x in t[0]], [x for t in tasks for x in t[1]]
    n, lost, won = len(a), sum(max(0, x - y) for x, y in zip(a, b)), sum(max(0, y - x) for x, y in zip(a, b))
    each = [sum(q) / len(q) - sum(p) / len(p) for p, q in tasks]
    mean, low, high = limits(each) if len(each) > 1 else (each[0], each[0], each[0])
    up = lambda hits: most(math.ceil(hits - 1e-9), n)  # noqa: E731
    return mean, max(-1.0, min(low, won / n - up(lost))), min(1.0, max(high, up(won) - lost / n))


def fewer(got: dict) -> bool:
    """Whether a side solves fewer than the other: the whole range of the difference lies below zero, however small that is."""
    return got["solved"][2] < 0


def ratio(pairs: list) -> tuple:
    """`pairs` has (dollars of a, dollars of b) for each task. How many times as much b costs, the mean of the logarithms over the tasks, with its 95% range; none for one task."""
    logs = [math.log(b / a) for a, b in pairs if a > 0 and b > 0]
    if len(logs) < 2:
        return (math.exp(logs[0]) if logs else float("nan"), None, None)
    return tuple(map(math.exp, limits(logs)))


def until_solved(blocks: list, side: str) -> float:
    """What a task cost a side until it was solved, the mean of its runs: each prompt that a run didn't solve, seen or not, is charged once more what BASE pays for it."""
    base = [b[conf.BASE] for b in blocks if conf.BASE in b]
    again = [sum(r["prompts"][i]["usd"] for r in base) / len(base) for i in range(len(base[0]["prompts"]))] if base else []
    return sum(b[side]["usd"] + sum(usd for p, usd in zip(b[side]["prompts"], again) if not p["solved"]) for b in blocks) / len(blocks)


def pair(tasks: dict, a: str, b: str) -> dict:
    """Side b against side a over the blocks that have both: the difference in what was solved, the ratio of what was spent, and until solved the ratio, the mean difference in dollars a task
    with its limits, and how many times as much all tasks together cost."""
    both = {t: [x for x in blocks if a in x and b in x] for t, blocks in tasks.items()}
    both = {t: x for t, x in both.items() if x}
    if not both:
        return {"tasks": 0, "blocks": 0}
    mean, paid = lambda t, s: sum(x[s]["usd"] for x in both[t]) / len(both[t]), [(until_solved(v, a), until_solved(v, b)) for v in both.values()]  # noqa: E731
    return {"tasks": len(both), "blocks": sum(map(len, both.values())), "solved": difference([([x[a]["share"] for x in v], [x[b]["share"] for x in v]) for v in both.values()]),
            "spent": ratio([(mean(t, a), mean(t, b)) for t in both]), "until": ratio(paid), "all": sum(y for _, y in paid) / sum(x for x, _ in paid),
            "dollars": limits([y - x for x, y in paid]) if len(paid) > 1 else (paid[0][1] - paid[0][0], None, None)}


# ---- a trial's stop

def stops(tasks: dict, at: int) -> dict:
    """The sides that stop after round `at` (1 is the first), each with the reason in words. `tasks` has the complete rounds alone."""
    out = {}
    if at < conf.NUMBERS["look_from"]:
        return out
    for s in conf.stoppable():
        got = pair(tasks, conf.BASE, s)
        if not got["tasks"]:
            continue
        less, more = -100 * got["solved"][0], got["until"][0]
        why = [w for w, yes in ((f"it solved {less:.0f} in 100 fewer than {conf.BASE}", less >= conf.NUMBERS["fewer"] - 1e-9),
                                (f"its work cost {more:.2f} times as much until solved", more >= conf.NUMBERS["dearer"] - 1e-9)) if yes]
        if why:
            out[s] = " and ".join(why)
    return out


# ---- a proof's claims

def cheaper(got: dict) -> bool:
    """By the ratio, where each task counts the same, and by the dollars, where a dear task counts for more: else a side that saves on small tasks and pays as much more on dear ones would pass."""
    return got["until"][2] is not None and got["until"][2] < 1 and got["dollars"][2] < 0


def holds(got: dict, word: str) -> bool:
    """Whether a claim's word holds. "costs less" goes by the work until solved, and has to hold with each single task left out, so that no one task makes it. "solves fewer" comes before
    "solves as often"."""
    if got["tasks"] < max(2, conf.NUMBERS["least_tasks"]):
        return False
    if word == "solves more":
        return got["solved"][1] > 0
    if word == "solves as often":
        return got["solved"][1] >= -conf.NUMBERS["margin"] / 100 and not fewer(got)
    return cheaper(got)


def claim(tasks: dict, side: str, against: str, words: list) -> dict:
    """{word: whether it holds}, over all tasks of the proof."""
    got = pair(tasks, against, side)
    out = {w: holds(got, w) for w in words}
    if out.get("costs less"):
        both = {t: v for t, v in tasks.items() if any(side in x and against in x for x in v)}
        out["costs less"] = all(cheaper(pair({k: v for k, v in both.items() if k != t}, against, side)) for t in both)
    return out
