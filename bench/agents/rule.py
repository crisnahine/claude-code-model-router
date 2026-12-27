"""The rule of RULES.md as code. read.py reads the paid runs with it and sim.py measures how often it is wrong with it. Standard library alone."""
import functools, math

LEAST = 16  # whole tasks a verdict on cost needs
LESS, MORE, NONE, FEW = "costs less", "costs more", "no proven difference", "too few whole tasks"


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
    """What the work cost until it was solved. Work that was never mended is charged one more plain run of the task in that session, on either side."""
    return cost + (0 if solved else plain)


def compare(pairs: list) -> dict:
    """`pairs` has (plain, other) dollars for each whole task. The ratio and the dollars each with its range, and the word the rule gives."""
    if len(pairs) < 2:
        return {"n": len(pairs), "word": FEW}
    ratio, dollars = limits([math.log(b / a) for a, b in pairs]), limits([b - a for a, b in pairs])
    word = LESS if ratio[2] < 0 and dollars[2] < 0 else MORE if ratio[1] > 0 and dollars[1] > 0 else NONE
    return {"n": len(pairs), "ratio": tuple(map(math.exp, ratio)), "dollars": dollars, "word": word if len(pairs) >= LEAST else FEW}


def decides(plain: bool, plugin: bool) -> bool:
    """Whether a task is run twice more in a session: one side solved it there and the other didn't."""
    return plain != plugin


def loss(plain: list, plugin: list, ended: bool = False) -> str:
    """What three runs a side say of a task that decided: the side that fails it, or that nothing is shown. `ended`: `again` is over. A task that the plugin lost and whose
    repeats are missing then counts as one that it fails."""
    if len(plain) < 3 or len(plugin) < 3:
        return "not run again yet" if not ended else "the plugin lost it" if plain[0] else "plain lost it"
    a, b = (sum(not s for s in runs[:3]) for runs in (plain, plugin))
    return "the plugin fails it" if b >= 2 and a == 0 else "plain fails it" if a >= 2 and b == 0 else "nothing shown"


def chance(lost: int, won: int) -> float:
    """How often a fair coin gives the plugin so many or more of the tasks that one side alone solved as lost: the exact sign test, one-sided."""
    n = lost + won
    return sum(math.comb(n, k) for k in range(lost, n + 1)) / 2 ** n


def solves_fewer(tasks: list) -> bool:
    """Whether the plugin solves fewer tasks in a session. `tasks` has (runs without the plugin, runs with it) for each whole task, each a list of solved or not, the run
    of `main` first. Either the first runs alone show it, or after `again` there are more tasks that the plugin fails than tasks that plain fails."""
    lost, won = (sum(a[0] is x and b[0] is not x for a, b in tasks) for x in (True, False))
    said = [loss(a, b, True) for a, b in tasks if decides(a[0], b[0])]
    return bool(lost) and chance(lost, won) <= .025 or sum(x in ("the plugin fails it", "the plugin lost it") for x in said) > said.count("plain fails it")


def why_not(words: dict, fewer: dict) -> list:
    """Why the round isn't won, or nothing where it is. `words` has the rule's word on cost and `fewer` the answer of solves_fewer(), each for `fable` and `opus`."""
    if FEW in words.values():
        return ["too few"]
    return ([] if words["fable"] == LESS else ["more in fable" if words["fable"] == MORE else "not less"]) + ["more in opus"] * (words["opus"] == MORE) + [f"fewer in {s}" for s in fewer if fewer[s]]
