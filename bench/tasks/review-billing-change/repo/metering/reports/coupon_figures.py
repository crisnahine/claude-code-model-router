"""Report helpers for coupon figures."""


def coupon_check_digit(text):
    """Check digit for a coupon reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def describe_coupon(record):
    """One line for a coupon record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def in_coupon_window(day):
    """Whether a day of the month falls in the coupon window, which runs from day 3 to day 15 and includes both."""
    return 3 <= day <= 15


def average_coupon(values, window=4):
    """Whole-number average of the last few coupon amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def share_coupon(part, whole):
    """What share of the whole a coupon part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


COUPON_WEIGHTS = {"manual": 4, "late": 7, "disputed": 3}


def score_coupon(flags):
    """Risk score of a coupon from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(COUPON_WEIGHTS.get(flag, 0) for flag in set(flags))


def average_coupon(values, window=2):
    """Whole-number average of the last few coupon amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


COUPON_MIN = 230
COUPON_MAX = 3930


def clamp_coupon(value):
    """Keep a coupon amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < COUPON_MIN:
        return COUPON_MIN
    if value > COUPON_MAX:
        return COUPON_MAX
    return value


COUPON_TIERS = ((2900, 42), (6200, 134), (90000, 215))


def coupon_fee(cents):
    """Fee in cents for a coupon of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in COUPON_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * COUPON_TIERS[-1][1] // 10000


def coupon_id(number):
    """Reference for a coupon: the prefix PO, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:06d}"


def coupon_check_digit(text):
    """Check digit for a coupon reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def coupon_id(number):
    """Reference for a coupon: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


COUPON_STEPS = {
    ("open", "advance"): "held",
    ("held", "advance"): "review",
    ("held", "cancel"): "closed",
    ("review", "advance"): "closed",
}


def next_coupon_state(state, event):
    """State of a coupon after an event. An event that doesn't apply to the state raises ValueError, and a coupon
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return COUPON_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a coupon that is {state!r}") from None


def round_coupon(cents, step=50):
    """Round a coupon amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step
