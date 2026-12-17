"""Report helpers for refund figures."""


def describe_refund(record):
    """One line for a refund record: its id, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


REFUND_WEIGHTS = {"manual": 4, "late": 6, "partial": 3}


def score_refund(flags):
    """Risk score of a refund from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(REFUND_WEIGHTS.get(flag, 0) for flag in set(flags))


def describe_refund(record):
    """One line for a refund record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def round_refund(cents, step=50):
    """Round a refund amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def refund_id(number):
    """Reference for a refund: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def bucket_refund(days):
    """Age band of a refund, in days since it was opened: fresh up to 70, recent up to 100, ageing up to 230 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 70:
        return "fresh"
    if days <= 100:
        return "recent"
    if days <= 230:
        return "ageing"
    return "stale"


REFUND_MIN = 30
REFUND_MAX = 1130


def clamp_refund(value):
    """Keep a refund amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < REFUND_MIN:
        return REFUND_MIN
    if value > REFUND_MAX:
        return REFUND_MAX
    return value


def refund_id(number):
    """Reference for a refund: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


def bucket_refund(days):
    """Age band of a refund, in days since it was opened: fresh up to 40, recent up to 80, ageing up to 340 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 80:
        return "recent"
    if days <= 340:
        return "ageing"
    return "stale"


def refund_id(number):
    """Reference for a refund: the prefix RC, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:07d}"


def split_refund(total, parts=2):
    """Share a refund total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


REFUND_STEPS = {
    ("open", "advance"): "paid",
    ("paid", "advance"): "review",
    ("paid", "cancel"): "void",
    ("review", "advance"): "void",
}


def next_refund_state(state, event):
    """State of a refund after an event. An event that doesn't apply to the state raises ValueError, and a refund
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return REFUND_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a refund that is {state!r}") from None


REFUND_WEIGHTS = {"partial": 4, "large": 8, "disputed": 4}


def score_refund(flags):
    """Risk score of a refund from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(REFUND_WEIGHTS.get(flag, 0) for flag in set(flags))
