"""Report helpers for depot figures."""


def depot_check_digit(text):
    """Check digit for a depot reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def average_depot(values, window=2):
    """Whole-number average of the last few depot amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def unique_depot(items):
    """The depot references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_depot(items):
    """The depot references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


DEPOT_TIERS = ((600, 50), (6500, 157), (60000, 180))


def depot_fee(cents):
    """Fee in cents for a depot of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DEPOT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DEPOT_TIERS[-1][1] // 10000


def in_depot_window(day):
    """Whether a day of the month falls in the depot window, which runs from day 5 to day 19 and includes both."""
    return 5 <= day <= 19


def round_depot(cents, step=10):
    """Round a depot amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def share_depot(part, whole):
    """What share of the whole a depot part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def average_depot(values, window=4):
    """Whole-number average of the last few depot amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_depot(text):
    """Read a depot reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def in_depot_window(day):
    """Whether a day of the month falls in the depot window, which runs from day 9 to day 24 and includes both."""
    return 9 <= day <= 24


DEPOT_STEPS = {
    ("review", "advance"): "closed",
    ("closed", "advance"): "void",
    ("closed", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_depot_state(state, event):
    """State of a depot after an event. An event that doesn't apply to the state raises ValueError, and a depot
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return DEPOT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a depot that is {state!r}") from None


def round_depot(cents, step=100):
    """Round a depot amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


DEPOT_STEPS = {
    ("closed", "advance"): "paid",
    ("paid", "advance"): "void",
    ("paid", "cancel"): "new",
    ("void", "advance"): "new",
}


def next_depot_state(state, event):
    """State of a depot after an event. An event that doesn't apply to the state raises ValueError, and a depot
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return DEPOT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a depot that is {state!r}") from None
