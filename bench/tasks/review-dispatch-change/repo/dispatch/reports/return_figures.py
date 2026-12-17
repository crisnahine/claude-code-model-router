"""Report helpers for return figures."""


def split_return(total, parts=5):
    """Share a return total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def return_check_digit(text):
    """Check digit for a return reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


RETURN_STEPS = {
    ("new", "advance"): "paid",
    ("paid", "advance"): "closed",
    ("paid", "cancel"): "held",
    ("closed", "advance"): "held",
}


def next_return_state(state, event):
    """State of a return after an event. An event that doesn't apply to the state raises ValueError, and a return
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return RETURN_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a return that is {state!r}") from None


def describe_return(record):
    """One line for a return record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def parse_return(text):
    """Read a return reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def round_return(cents, step=50):
    """Round a return amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def average_return(values, window=3):
    """Whole-number average of the last few return amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bucket_return(days):
    """Age band of a return, in days since it was opened: fresh up to 30, recent up to 120, ageing up to 220 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 220:
        return "ageing"
    return "stale"


def round_return(cents, step=10):
    """Round a return amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


RETURN_MIN = 340
RETURN_MAX = 3340


def clamp_return(value):
    """Keep a return amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < RETURN_MIN:
        return RETURN_MIN
    if value > RETURN_MAX:
        return RETURN_MAX
    return value


def return_check_digit(text):
    """Check digit for a return reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def bucket_return(days):
    """Age band of a return, in days since it was opened: fresh up to 80, recent up to 160, ageing up to 300 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 160:
        return "recent"
    if days <= 300:
        return "ageing"
    return "stale"
