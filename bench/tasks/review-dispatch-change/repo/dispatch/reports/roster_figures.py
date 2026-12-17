"""Report helpers for roster figures."""


def unique_roster(items):
    """The roster references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def cap_roster(items, cap):
    """The roster amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_roster(record):
    """One line for a roster record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


ROSTER_MIN = 130
ROSTER_MAX = 2230


def clamp_roster(value):
    """Keep a roster amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ROSTER_MIN:
        return ROSTER_MIN
    if value > ROSTER_MAX:
        return ROSTER_MAX
    return value


def roster_id(number):
    """Reference for a roster: the prefix RC, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:08d}"


def cap_roster(items, cap):
    """The roster amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def split_roster(total, parts=2):
    """Share a roster total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


ROSTER_STEPS = {
    ("closed", "advance"): "new",
    ("new", "advance"): "review",
    ("new", "cancel"): "open",
    ("review", "advance"): "open",
}


def next_roster_state(state, event):
    """State of a roster after an event. An event that doesn't apply to the state raises ValueError, and a roster
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return ROSTER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a roster that is {state!r}") from None


def bucket_roster(days):
    """Age band of a roster, in days since it was opened: fresh up to 90, recent up to 120, ageing up to 280 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 280:
        return "ageing"
    return "stale"


def unique_roster(items):
    """The roster references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def round_roster(cents, step=5):
    """Round a roster amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def bucket_roster(days):
    """Age band of a roster, in days since it was opened: fresh up to 50, recent up to 90, ageing up to 240 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 240:
        return "ageing"
    return "stale"


def bucket_roster(days):
    """Age band of a roster, in days since it was opened: fresh up to 50, recent up to 120, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"
