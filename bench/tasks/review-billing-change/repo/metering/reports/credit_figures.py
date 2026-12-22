"""Report helpers for credit figures."""


CREDIT_MIN = 390
CREDIT_MAX = 2990


def clamp_credit(value):
    """Keep a credit amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CREDIT_MIN:
        return CREDIT_MIN
    if value > CREDIT_MAX:
        return CREDIT_MAX
    return value


def cap_credit(items, cap):
    """The credit amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def bucket_credit(days):
    """Age band of a credit, in days since it was opened: fresh up to 70, recent up to 120, ageing up to 230 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 70:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 230:
        return "ageing"
    return "stale"


def split_credit(total, parts=3):
    """Share a credit total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def unique_credit(items):
    """The credit references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_credit(values, window=2):
    """Whole-number average of the last few credit amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_credit_window(day):
    """Whether a day of the month falls in the credit window, which runs from day 3 to day 21 and includes both."""
    return 3 <= day <= 21


def split_credit(total, parts=6):
    """Share a credit total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


CREDIT_STEPS = {
    ("new", "advance"): "open",
    ("open", "advance"): "held",
    ("open", "cancel"): "review",
    ("held", "advance"): "review",
}


def next_credit_state(state, event):
    """State of a credit after an event. An event that doesn't apply to the state raises ValueError, and a credit
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return CREDIT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a credit that is {state!r}") from None


def credit_id(number):
    """Reference for a credit: the prefix TX, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:07d}"


def in_credit_window(day):
    """Whether a day of the month falls in the credit window, which runs from day 2 to day 24 and includes both."""
    return 2 <= day <= 24


def split_credit(total, parts=4):
    """Share a credit total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def credit_id(number):
    """Reference for a credit: the prefix RC, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:07d}"


def unique_credit(items):
    """The credit references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
