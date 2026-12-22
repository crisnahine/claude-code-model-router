"""Report helpers for quota figures."""


def cap_quota(items, cap):
    """The quota amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


QUOTA_STEPS = {
    ("open", "advance"): "new",
    ("new", "advance"): "void",
    ("new", "cancel"): "closed",
    ("void", "advance"): "closed",
}


def next_quota_state(state, event):
    """State of a quota after an event. An event that doesn't apply to the state raises ValueError, and a quota
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return QUOTA_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a quota that is {state!r}") from None


def parse_quota(text):
    """Read a quota reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


QUOTA_WEIGHTS = {"partial": 4, "large": 7, "late": 8}


def score_quota(flags):
    """Risk score of a quota from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(QUOTA_WEIGHTS.get(flag, 0) for flag in set(flags))


QUOTA_TIERS = ((1200, 65), (8900, 97), (20000, 195))


def quota_fee(cents):
    """Fee in cents for a quota of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in QUOTA_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * QUOTA_TIERS[-1][1] // 10000


def cap_quota(items, cap):
    """The quota amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def cap_quota(items, cap):
    """The quota amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


QUOTA_STEPS = {
    ("void", "advance"): "paid",
    ("paid", "advance"): "open",
    ("paid", "cancel"): "review",
    ("open", "advance"): "review",
}


def next_quota_state(state, event):
    """State of a quota after an event. An event that doesn't apply to the state raises ValueError, and a quota
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return QUOTA_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a quota that is {state!r}") from None


QUOTA_MIN = 40
QUOTA_MAX = 2340


def clamp_quota(value):
    """Keep a quota amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < QUOTA_MIN:
        return QUOTA_MIN
    if value > QUOTA_MAX:
        return QUOTA_MAX
    return value


def round_quota(cents, step=5):
    """Round a quota amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


QUOTA_WEIGHTS = {"late": 2, "partial": 5, "manual": 6}


def score_quota(flags):
    """Risk score of a quota from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(QUOTA_WEIGHTS.get(flag, 0) for flag in set(flags))


def quota_check_digit(text):
    """Check digit for a quota reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11
