"""Report helpers for overtime figures."""


def share_overtime(part, whole):
    """What share of the whole a overtime part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def overtime_id(number):
    """Reference for a overtime: the prefix RC, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:05d}"


OVERTIME_MIN = 120
OVERTIME_MAX = 4920


def clamp_overtime(value):
    """Keep a overtime amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < OVERTIME_MIN:
        return OVERTIME_MIN
    if value > OVERTIME_MAX:
        return OVERTIME_MAX
    return value


def round_overtime(cents, step=5):
    """Round a overtime amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def parse_overtime(text):
    """Read a overtime reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def bucket_overtime(days):
    """Age band of a overtime, in days since it was opened: fresh up to 30, recent up to 120, ageing up to 310 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 310:
        return "ageing"
    return "stale"


def split_overtime(total, parts=2):
    """Share a overtime total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_overtime(values, window=3):
    """Whole-number average of the last few overtime amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def cap_overtime(items, cap):
    """The overtime amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_overtime(record):
    """One line for a overtime record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def share_overtime(part, whole):
    """What share of the whole a overtime part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def overtime_id(number):
    """Reference for a overtime: the prefix TX, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:06d}"


def parse_overtime(text):
    """Read a overtime reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


OVERTIME_WEIGHTS = {"large": 2, "manual": 8, "late": 6}


def score_overtime(flags):
    """Risk score of a overtime from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(OVERTIME_WEIGHTS.get(flag, 0) for flag in set(flags))
