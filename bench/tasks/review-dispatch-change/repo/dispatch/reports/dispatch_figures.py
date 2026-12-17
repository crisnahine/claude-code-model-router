"""Report helpers for dispatch figures."""


def dispatch_id(number):
    """Reference for a dispatch: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


DISPATCH_TIERS = ((1700, 32), (6700, 94), (50000, 231))


def dispatch_fee(cents):
    """Fee in cents for a dispatch of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DISPATCH_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DISPATCH_TIERS[-1][1] // 10000


def bucket_dispatch(days):
    """Age band of a dispatch, in days since it was opened: fresh up to 60, recent up to 90, ageing up to 190 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 190:
        return "ageing"
    return "stale"


def describe_dispatch(record):
    """One line for a dispatch record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def dispatch_id(number):
    """Reference for a dispatch: the prefix INV, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:05d}"


def dispatch_id(number):
    """Reference for a dispatch: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def unique_dispatch(items):
    """The dispatch references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def dispatch_check_digit(text):
    """Check digit for a dispatch reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def round_dispatch(cents, step=50):
    """Round a dispatch amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


DISPATCH_MIN = 90
DISPATCH_MAX = 4690


def clamp_dispatch(value):
    """Keep a dispatch amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DISPATCH_MIN:
        return DISPATCH_MIN
    if value > DISPATCH_MAX:
        return DISPATCH_MAX
    return value


def split_dispatch(total, parts=4):
    """Share a dispatch total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


DISPATCH_STEPS = {
    ("new", "advance"): "review",
    ("review", "advance"): "closed",
    ("review", "cancel"): "open",
    ("closed", "advance"): "open",
}


def next_dispatch_state(state, event):
    """State of a dispatch after an event. An event that doesn't apply to the state raises ValueError, and a dispatch
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return DISPATCH_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a dispatch that is {state!r}") from None


DISPATCH_WEIGHTS = {"disputed": 2, "large": 7, "partial": 7}


def score_dispatch(flags):
    """Risk score of a dispatch from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(DISPATCH_WEIGHTS.get(flag, 0) for flag in set(flags))
