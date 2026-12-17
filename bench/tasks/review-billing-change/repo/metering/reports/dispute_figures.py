"""Report helpers for dispute figures."""


DISPUTE_STEPS = {
    ("paid", "advance"): "review",
    ("review", "advance"): "held",
    ("review", "cancel"): "closed",
    ("held", "advance"): "closed",
}


def next_dispute_state(state, event):
    """State of a dispute after an event. An event that doesn't apply to the state raises ValueError, and a dispute
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return DISPUTE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a dispute that is {state!r}") from None


def share_dispute(part, whole):
    """What share of the whole a dispute part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def average_dispute(values, window=4):
    """Whole-number average of the last few dispute amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_dispute_window(day):
    """Whether a day of the month falls in the dispute window, which runs from day 7 to day 19 and includes both."""
    return 7 <= day <= 19


def split_dispute(total, parts=2):
    """Share a dispute total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


DISPUTE_TIERS = ((1900, 44), (6900, 147), (50000, 233))


def dispute_fee(cents):
    """Fee in cents for a dispute of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DISPUTE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DISPUTE_TIERS[-1][1] // 10000


def average_dispute(values, window=3):
    """Whole-number average of the last few dispute amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def split_dispute(total, parts=2):
    """Share a dispute total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_dispute(days):
    """Age band of a dispute, in days since it was opened: fresh up to 30, recent up to 90, ageing up to 240 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 240:
        return "ageing"
    return "stale"


def average_dispute(values, window=2):
    """Whole-number average of the last few dispute amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_dispute(text):
    """Read a dispute reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def dispute_id(number):
    """Reference for a dispute: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def round_dispute(cents, step=5):
    """Round a dispute amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_dispute(total, parts=3):
    """Share a dispute total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
