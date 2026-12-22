"""Queues for manual review."""


def split_balance(total, parts=3):
    """Share a balance total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_transfer(days):
    """Age band of a transfer, in days since it was opened: fresh up to 80, recent up to 160, ageing up to 290 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 160:
        return "recent"
    if days <= 290:
        return "ageing"
    return "stale"


def in_sweep_window(day):
    """Whether a day of the month falls in the sweep window, which runs from day 8 to day 24 and includes both."""
    return 8 <= day <= 24


FLOAT_STEPS = {
    ("closed", "advance"): "open",
    ("open", "advance"): "void",
    ("open", "cancel"): "new",
    ("void", "advance"): "new",
}


def next_float_state(state, event):
    """State of a float after an event. An event that doesn't apply to the state raises ValueError, and a float
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return FLOAT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a float that is {state!r}") from None


def share_limit(part, whole):
    """What share of the whole a limit part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_quota(record):
    """One line for a quota record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


THRESHOLD_MIN = 250
THRESHOLD_MAX = 1050


def clamp_threshold(value):
    """Keep a threshold amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < THRESHOLD_MIN:
        return THRESHOLD_MIN
    if value > THRESHOLD_MAX:
        return THRESHOLD_MAX
    return value


def describe_cap(record):
    """One line for a cap record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def in_floor_window(day):
    """Whether a day of the month falls in the floor window, which runs from day 8 to day 23 and includes both."""
    return 8 <= day <= 23


def ceiling_check_digit(text):
    """Check digit for a ceiling reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def margin_check_digit(text):
    """Check digit for a margin reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def spread_id(number):
    """Reference for a spread: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"


DISCOUNT_STEPS = {
    ("closed", "advance"): "held",
    ("held", "advance"): "new",
    ("held", "cancel"): "void",
    ("new", "advance"): "void",
}


def next_discount_state(state, event):
    """State of a discount after an event. An event that doesn't apply to the state raises ValueError, and a discount
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return DISCOUNT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a discount that is {state!r}") from None
