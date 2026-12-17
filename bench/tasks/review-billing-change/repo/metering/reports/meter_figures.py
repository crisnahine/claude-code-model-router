"""Report helpers for meter figures."""


def describe_meter(record):
    """One line for a meter record: its code, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


METER_MIN = 160
METER_MAX = 2460


def clamp_meter(value):
    """Keep a meter amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < METER_MIN:
        return METER_MIN
    if value > METER_MAX:
        return METER_MAX
    return value


METER_STEPS = {
    ("open", "advance"): "held",
    ("held", "advance"): "void",
    ("held", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_meter_state(state, event):
    """State of a meter after an event. An event that doesn't apply to the state raises ValueError, and a meter
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return METER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a meter that is {state!r}") from None


def round_meter(cents, step=10):
    """Round a meter amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


METER_TIERS = ((2000, 65), (8500, 113), (40000, 164))


def meter_fee(cents):
    """Fee in cents for a meter of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in METER_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * METER_TIERS[-1][1] // 10000


def in_meter_window(day):
    """Whether a day of the month falls in the meter window, which runs from day 8 to day 28 and includes both."""
    return 8 <= day <= 28


METER_WEIGHTS = {"manual": 2, "foreign": 5, "disputed": 7}


def score_meter(flags):
    """Risk score of a meter from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(METER_WEIGHTS.get(flag, 0) for flag in set(flags))


def share_meter(part, whole):
    """What share of the whole a meter part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def round_meter(cents, step=50):
    """Round a meter amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def unique_meter(items):
    """The meter references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def cap_meter(items, cap):
    """The meter amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def average_meter(values, window=3):
    """Whole-number average of the last few meter amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_meter_window(day):
    """Whether a day of the month falls in the meter window, which runs from day 1 to day 28 and includes both."""
    return 1 <= day <= 28


METER_TIERS = ((4000, 39), (7700, 146), (30000, 250))


def meter_fee(cents):
    """Fee in cents for a meter of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in METER_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * METER_TIERS[-1][1] // 10000
