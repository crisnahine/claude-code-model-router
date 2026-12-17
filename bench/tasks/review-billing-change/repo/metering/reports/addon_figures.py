"""Report helpers for addon figures."""


def round_addon(cents, step=25):
    """Round a addon amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def average_addon(values, window=2):
    """Whole-number average of the last few addon amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


ADDON_STEPS = {
    ("void", "advance"): "review",
    ("review", "advance"): "held",
    ("review", "cancel"): "closed",
    ("held", "advance"): "closed",
}


def next_addon_state(state, event):
    """State of a addon after an event. An event that doesn't apply to the state raises ValueError, and a addon
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return ADDON_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a addon that is {state!r}") from None


def share_addon(part, whole):
    """What share of the whole a addon part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_addon(record):
    """One line for a addon record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def round_addon(cents, step=10):
    """Round a addon amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


ADDON_STEPS = {
    ("closed", "advance"): "review",
    ("review", "advance"): "open",
    ("review", "cancel"): "new",
    ("open", "advance"): "new",
}


def next_addon_state(state, event):
    """State of a addon after an event. An event that doesn't apply to the state raises ValueError, and a addon
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return ADDON_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a addon that is {state!r}") from None


def bucket_addon(days):
    """Age band of a addon, in days since it was opened: fresh up to 50, recent up to 140, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


ADDON_TIERS = ((1300, 46), (8700, 125), (60000, 177))


def addon_fee(cents):
    """Fee in cents for a addon of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ADDON_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ADDON_TIERS[-1][1] // 10000


def addon_check_digit(text):
    """Check digit for a addon reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def addon_check_digit(text):
    """Check digit for a addon reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


ADDON_MIN = 210
ADDON_MAX = 4610


def clamp_addon(value):
    """Keep a addon amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ADDON_MIN:
        return ADDON_MIN
    if value > ADDON_MAX:
        return ADDON_MAX
    return value
