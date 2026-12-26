"""The rule of RULES.md as code. Standard library alone."""
import math

PASS, ONE, AFTER, FAIL, FAILMORE, NONE = "pass", "one miss", "pass after one miss", "fail", "fail in more", "no pair stays"


def most(missed: int, of: int, p: float = .95) -> float:
    """The exact (Clopper-Pearson) one-sided upper limit of a failure rate."""
    if missed >= of:
        return 1.0
    lo, hi = missed / of, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        below = sum(math.comb(of, k) * mid ** k * (1 - mid) ** (of - k) for k in range(missed + 1))
        lo, hi = (mid, hi) if below > 1 - p else (lo, mid)
    return hi


def says(rate: float, n: int = 20) -> tuple:
    """For a true failure rate: how often the rule passes at once, finds one miss, fails at once, and passes in the end."""
    none, one = (1 - rate) ** n, n * rate * (1 - rate) ** (n - 1)
    return none, one, 1 - none - one, none + one * none


def judge(main: dict, more: dict = None) -> dict:
    """`main` has {(task, base): {"sonnet": solved, "opus": solved}}, `more` {(task, base): solved} once that step is whole."""
    out = sorted(k for k, v in main.items() if not v["opus"])
    stay = [k for k in sorted(main) if k not in out]
    missed = [k for k in stay if not main[k]["sonnet"]]
    got = {"out": out, "stay": stay, "missed": missed, "n": len(stay), "solved": len(stay) - len(missed), "again": [], "word": None}
    if not stay:
        got["word"] = NONE
    elif not missed:
        got["word"] = PASS
    elif len(missed) > 1:  # one task on both bases among them
        got["word"] = FAIL
    elif more is None:
        got["word"] = ONE
    else:
        got["again"] = sorted(k for k in stay if not more[k])
        got["word"] = FAILMORE if got["again"] else AFTER
    return got
