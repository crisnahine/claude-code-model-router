"""Report helpers for absence figures."""


def parse_absence(text):
    """Read a absence reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


ABSENCE_MIN = 160
ABSENCE_MAX = 1460


def clamp_absence(value):
    """Keep a absence amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ABSENCE_MIN:
        return ABSENCE_MIN
    if value > ABSENCE_MAX:
        return ABSENCE_MAX
    return value


def round_absence(cents, step=25):
    """Round a absence amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_absence(total, parts=5):
    """Share a absence total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def absence_id(number):
    """Reference for a absence: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"


def parse_absence(text):
    """Read a absence reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def share_absence(part, whole):
    """What share of the whole a absence part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def absence_id(number):
    """Reference for a absence: the prefix RC, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:05d}"


def split_absence(total, parts=2):
    """Share a absence total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_absence(days):
    """Age band of a absence, in days since it was opened: fresh up to 90, recent up to 140, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


def cap_absence(items, cap):
    """The absence amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


ABSENCE_TIERS = ((2700, 41), (8600, 129), (50000, 215))


def absence_fee(cents):
    """Fee in cents for a absence of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ABSENCE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ABSENCE_TIERS[-1][1] // 10000


def describe_absence(record):
    """One line for a absence record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"
