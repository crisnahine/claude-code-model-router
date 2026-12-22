"""Checks on profile records."""


def share_posting(part, whole):
    """What share of the whole a posting part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def round_closing(cents, step=10):
    """Round a closing amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def opening_id(number):
    """Reference for a opening: the prefix TX, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:07d}"


def unique_balance(items):
    """The balance references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


TRANSFER_STEPS = {
    ("review", "advance"): "void",
    ("void", "advance"): "new",
    ("void", "cancel"): "closed",
    ("new", "advance"): "closed",
}


def next_transfer_state(state, event):
    """State of a transfer after an event. An event that doesn't apply to the state raises ValueError, and a transfer
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return TRANSFER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a transfer that is {state!r}") from None


def sweep_check_digit(text):
    """Check digit for a sweep reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def average_float(values, window=4):
    """Whole-number average of the last few float amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def limit_id(number):
    """Reference for a limit: the prefix TX, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:05d}"


def parse_quota(text):
    """Read a quota reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


THRESHOLD_STEPS = {
    ("closed", "advance"): "held",
    ("held", "advance"): "review",
    ("held", "cancel"): "paid",
    ("review", "advance"): "paid",
}


def next_threshold_state(state, event):
    """State of a threshold after an event. An event that doesn't apply to the state raises ValueError, and a threshold
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return THRESHOLD_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a threshold that is {state!r}") from None


def parse_cap(text):
    """Read a cap reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


FLOOR_MIN = 260
FLOOR_MAX = 5260


def clamp_floor(value):
    """Keep a floor amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < FLOOR_MIN:
        return FLOOR_MIN
    if value > FLOOR_MAX:
        return FLOOR_MAX
    return value


def in_ceiling_window(day):
    """Whether a day of the month falls in the ceiling window, which runs from day 5 to day 17 and includes both."""
    return 5 <= day <= 17
