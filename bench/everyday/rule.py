"""The rule of RULES.md as code. read.py reads the paid runs with it and sim.py measures how often it is wrong with it. Standard library alone."""
import functools, math

LEAST = 12  # tasks a verdict needs
WORST = .10  # solving at most this much less often still counts as kept
LESS, MORE, NONE, FEW = "costs less", "costs more", "no proven difference", "too few tasks"
KEPT, FEWER, OPEN = "kept", "solves fewer", "not shown"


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


def until_solved(cost: float, solved: bool, plain: float) -> float:
    """What the work cost until it was solved. A run that didn't solve it, whether a person could see that or not, is charged one more plain run of the task, in any arm."""
    return cost + (0 if solved else plain)


def _word(pairs: list) -> str:
    ratio, dollars = limits([math.log(b / a) for a, b in pairs]), limits([b - a for a, b in pairs])
    return LESS if ratio[2] < 0 and dollars[2] < 0 else MORE if ratio[1] > 0 and dollars[1] > 0 else NONE


def compare(pairs: list) -> dict:
    """`pairs` has (plain, other) dollars for each task, each the mean of its runs. The ratio and the dollars each with its range, all dollars together, and the word the
    rule gives. A word stands only if it holds with each single task left out, so that no one task makes it."""
    if len(pairs) < 3:
        return {"n": len(pairs), "word": FEW}
    ratio, dollars, word = limits([math.log(b / a) for a, b in pairs]), limits([b - a for a, b in pairs]), _word(pairs)
    if word != NONE and any(_word(pairs[:i] + pairs[i + 1:]) != word for i in range(len(pairs))):
        word = NONE
    return {"n": len(pairs), "ratio": tuple(map(math.exp, ratio)), "dollars": dollars, "all": sum(b for _, b in pairs) / sum(a for a, _ in pairs), "word": word if len(pairs) >= LEAST else FEW}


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


def quality(tasks: list) -> dict:
    """`tasks` has (plain, other) for each task, each a list of solved or not, run by run. `worse` is the most that the other arm may solve less often: the larger of
    two one-sided 97.5% limits, one by Student's t over the tasks, where failures sit on a few of them, and one exact over the blocks, where there are hardly any."""
    a, b = [x for t in tasks for x in t[0]], [x for t in tasks for x in t[1]]
    out = {"n": len(tasks), "runs": len(a), "plain": sum(a), "other": sum(b), "word": FEW}
    if len(tasks) < 2:
        return out
    mean, low, high = limits([sum(q) / len(q) - sum(p) / len(p) for p, q in tasks])
    lost, won = sum(x and not y for x, y in zip(a, b)), sum(y and not x for x, y in zip(a, b))
    worse = max(-low, most(lost, len(a)) - won / len(a))
    out.update(mean=mean, worse=worse, word=FEW if len(tasks) < LEAST else FEWER if high < 0 else KEPT if worse <= WORST else OPEN)
    return out


def fails(plain: list, other: list) -> bool:
    """Whether a task is named as one that the other arm fails: at least half of its runs, and none of plain's."""
    return len(other) >= 3 and all(plain) and 2 * sum(not x for x in other) >= len(other)
