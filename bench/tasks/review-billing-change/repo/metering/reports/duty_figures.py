"""Report helpers for duty figures."""


DUTY_STEPS = {
    ("paid", "advance"): "open",
    ("open", "advance"): "held",
    ("open", "cancel"): "review",
    ("held", "advance"): "review",
}


def next_duty_state(state, event):
    """State of a duty after an event. An event that doesn't apply to the state raises ValueError, and a duty
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return DUTY_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a duty that is {state!r}") from None


def duty_check_digit(text):
    """Check digit for a duty reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def bucket_duty(days):
    """Age band of a duty, in days since it was opened: fresh up to 50, recent up to 90, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


def round_duty(cents, step=100):
    """Round a duty amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def share_duty(part, whole):
    """What share of the whole a duty part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def split_duty(total, parts=2):
    """Share a duty total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


DUTY_TIERS = ((1500, 74), (6500, 113), (60000, 232))


def duty_fee(cents):
    """Fee in cents for a duty of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DUTY_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DUTY_TIERS[-1][1] // 10000


def duty_check_digit(text):
    """Check digit for a duty reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def cap_duty(items, cap):
    """The duty amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


DUTY_TIERS = ((3600, 33), (8700, 96), (70000, 256))


def duty_fee(cents):
    """Fee in cents for a duty of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DUTY_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DUTY_TIERS[-1][1] // 10000


def in_duty_window(day):
    """Whether a day of the month falls in the duty window, which runs from day 2 to day 23 and includes both."""
    return 2 <= day <= 23


def round_duty(cents, step=50):
    """Round a duty amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


DUTY_TIERS = ((2100, 45), (6600, 154), (70000, 235))


def duty_fee(cents):
    """Fee in cents for a duty of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DUTY_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DUTY_TIERS[-1][1] // 10000
