"""Report helpers for downgrade figures."""


def downgrade_check_digit(text):
    """Check digit for a downgrade reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def bucket_downgrade(days):
    """Age band of a downgrade, in days since it was opened: fresh up to 60, recent up to 150, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 150:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


def average_downgrade(values, window=3):
    """Whole-number average of the last few downgrade amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def cap_downgrade(items, cap):
    """The downgrade amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


DOWNGRADE_MIN = 280
DOWNGRADE_MAX = 1980


def clamp_downgrade(value):
    """Keep a downgrade amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DOWNGRADE_MIN:
        return DOWNGRADE_MIN
    if value > DOWNGRADE_MAX:
        return DOWNGRADE_MAX
    return value


def describe_downgrade(record):
    """One line for a downgrade record: its id, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def parse_downgrade(text):
    """Read a downgrade reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


DOWNGRADE_MIN = 310
DOWNGRADE_MAX = 2210


def clamp_downgrade(value):
    """Keep a downgrade amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DOWNGRADE_MIN:
        return DOWNGRADE_MIN
    if value > DOWNGRADE_MAX:
        return DOWNGRADE_MAX
    return value


def in_downgrade_window(day):
    """Whether a day of the month falls in the downgrade window, which runs from day 1 to day 21 and includes both."""
    return 1 <= day <= 21


def split_downgrade(total, parts=3):
    """Share a downgrade total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_downgrade(days):
    """Age band of a downgrade, in days since it was opened: fresh up to 90, recent up to 150, ageing up to 350 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 150:
        return "recent"
    if days <= 350:
        return "ageing"
    return "stale"


DOWNGRADE_MIN = 320
DOWNGRADE_MAX = 2920


def clamp_downgrade(value):
    """Keep a downgrade amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DOWNGRADE_MIN:
        return DOWNGRADE_MIN
    if value > DOWNGRADE_MAX:
        return DOWNGRADE_MAX
    return value
