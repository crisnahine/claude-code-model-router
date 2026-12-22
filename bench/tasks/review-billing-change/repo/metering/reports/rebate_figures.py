"""Report helpers for rebate figures."""


def rebate_id(number):
    """Reference for a rebate: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def share_rebate(part, whole):
    """What share of the whole a rebate part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


REBATE_TIERS = ((2200, 52), (8600, 144), (80000, 171))


def rebate_fee(cents):
    """Fee in cents for a rebate of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in REBATE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * REBATE_TIERS[-1][1] // 10000


def share_rebate(part, whole):
    """What share of the whole a rebate part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def average_rebate(values, window=4):
    """Whole-number average of the last few rebate amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def round_rebate(cents, step=25):
    """Round a rebate amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


REBATE_TIERS = ((500, 69), (8900, 92), (80000, 198))


def rebate_fee(cents):
    """Fee in cents for a rebate of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in REBATE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * REBATE_TIERS[-1][1] // 10000


def parse_rebate(text):
    """Read a rebate reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


REBATE_STEPS = {
    ("held", "advance"): "void",
    ("void", "advance"): "open",
    ("void", "cancel"): "new",
    ("open", "advance"): "new",
}


def next_rebate_state(state, event):
    """State of a rebate after an event. An event that doesn't apply to the state raises ValueError, and a rebate
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return REBATE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a rebate that is {state!r}") from None


def round_rebate(cents, step=5):
    """Round a rebate amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def round_rebate(cents, step=25):
    """Round a rebate amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_rebate(total, parts=4):
    """Share a rebate total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_rebate(days):
    """Age band of a rebate, in days since it was opened: fresh up to 30, recent up to 70, ageing up to 150 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 70:
        return "recent"
    if days <= 150:
        return "ageing"
    return "stale"
