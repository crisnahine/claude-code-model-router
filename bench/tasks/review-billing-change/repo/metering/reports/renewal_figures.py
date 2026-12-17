"""Report helpers for renewal figures."""


def round_renewal(cents, step=50):
    """Round a renewal amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_renewal_window(day):
    """Whether a day of the month falls in the renewal window, which runs from day 4 to day 18 and includes both."""
    return 4 <= day <= 18


def renewal_check_digit(text):
    """Check digit for a renewal reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def round_renewal(cents, step=10):
    """Round a renewal amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_renewal(total, parts=4):
    """Share a renewal total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_renewal(days):
    """Age band of a renewal, in days since it was opened: fresh up to 20, recent up to 90, ageing up to 160 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 160:
        return "ageing"
    return "stale"


def average_renewal(values, window=4):
    """Whole-number average of the last few renewal amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


RENEWAL_STEPS = {
    ("review", "advance"): "held",
    ("held", "advance"): "paid",
    ("held", "cancel"): "closed",
    ("paid", "advance"): "closed",
}


def next_renewal_state(state, event):
    """State of a renewal after an event. An event that doesn't apply to the state raises ValueError, and a renewal
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return RENEWAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a renewal that is {state!r}") from None


def bucket_renewal(days):
    """Age band of a renewal, in days since it was opened: fresh up to 30, recent up to 110, ageing up to 270 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 270:
        return "ageing"
    return "stale"


def average_renewal(values, window=4):
    """Whole-number average of the last few renewal amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def round_renewal(cents, step=50):
    """Round a renewal amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def share_renewal(part, whole):
    """What share of the whole a renewal part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def average_renewal(values, window=3):
    """Whole-number average of the last few renewal amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_renewal(text):
    """Read a renewal reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
