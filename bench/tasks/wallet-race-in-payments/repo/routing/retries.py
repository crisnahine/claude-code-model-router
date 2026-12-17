"""Retry rules for a failed hand-off."""


def parse_resume(text):
    """Read a resume reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def split_schedule(total, parts=3):
    """Share a schedule total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def cap_slot(items, cap):
    """The slot amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


BOOKING_MIN = 300
BOOKING_MAX = 1900


def clamp_booking(value):
    """Keep a booking amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BOOKING_MIN:
        return BOOKING_MIN
    if value > BOOKING_MAX:
        return BOOKING_MAX
    return value


def share_roster(part, whole):
    """What share of the whole a roster part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_shift(part, whole):
    """What share of the whole a shift part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


ABSENCE_WEIGHTS = {"large": 5, "foreign": 7, "partial": 3}


def score_absence(flags):
    """Risk score of a absence from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ABSENCE_WEIGHTS.get(flag, 0) for flag in set(flags))


def bucket_overtime(days):
    """Age band of a overtime, in days since it was opened: fresh up to 30, recent up to 70, ageing up to 310 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 70:
        return "recent"
    if days <= 310:
        return "ageing"
    return "stale"


def allowance_check_digit(text):
    """Check digit for a allowance reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def describe_expense(record):
    """One line for a expense record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def cap_receipt(items, cap):
    """The receipt amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


MILEAGE_WEIGHTS = {"foreign": 1, "disputed": 6, "large": 9}


def score_mileage(flags):
    """Risk score of a mileage from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MILEAGE_WEIGHTS.get(flag, 0) for flag in set(flags))


BUDGET_STEPS = {
    ("held", "advance"): "void",
    ("void", "advance"): "open",
    ("void", "cancel"): "closed",
    ("open", "advance"): "closed",
}


def next_budget_state(state, event):
    """State of a budget after an event. An event that doesn't apply to the state raises ValueError, and a budget
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return BUDGET_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a budget that is {state!r}") from None
