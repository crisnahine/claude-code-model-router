"""Report helpers for tariff figures."""


def average_tariff(values, window=3):
    """Whole-number average of the last few tariff amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bucket_tariff(days):
    """Age band of a tariff, in days since it was opened: fresh up to 40, recent up to 130, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


def parse_tariff(text):
    """Read a tariff reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def tariff_check_digit(text):
    """Check digit for a tariff reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


TARIFF_TIERS = ((2000, 36), (6400, 159), (70000, 227))


def tariff_fee(cents):
    """Fee in cents for a tariff of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in TARIFF_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * TARIFF_TIERS[-1][1] // 10000


def cap_tariff(items, cap):
    """The tariff amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def in_tariff_window(day):
    """Whether a day of the month falls in the tariff window, which runs from day 4 to day 16 and includes both."""
    return 4 <= day <= 16


def share_tariff(part, whole):
    """What share of the whole a tariff part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_tariff(part, whole):
    """What share of the whole a tariff part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


TARIFF_MIN = 350
TARIFF_MAX = 3750


def clamp_tariff(value):
    """Keep a tariff amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TARIFF_MIN:
        return TARIFF_MIN
    if value > TARIFF_MAX:
        return TARIFF_MAX
    return value


TARIFF_STEPS = {
    ("paid", "advance"): "closed",
    ("closed", "advance"): "review",
    ("closed", "cancel"): "open",
    ("review", "advance"): "open",
}


def next_tariff_state(state, event):
    """State of a tariff after an event. An event that doesn't apply to the state raises ValueError, and a tariff
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return TARIFF_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a tariff that is {state!r}") from None


def average_tariff(values, window=3):
    """Whole-number average of the last few tariff amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


TARIFF_STEPS = {
    ("open", "advance"): "void",
    ("void", "advance"): "held",
    ("void", "cancel"): "new",
    ("held", "advance"): "new",
}


def next_tariff_state(state, event):
    """State of a tariff after an event. An event that doesn't apply to the state raises ValueError, and a tariff
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return TARIFF_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a tariff that is {state!r}") from None
