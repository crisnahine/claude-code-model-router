"""Report helpers for cycle figures."""


def parse_cycle(text):
    """Read a cycle reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def unique_cycle(items):
    """The cycle references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def in_cycle_window(day):
    """Whether a day of the month falls in the cycle window, which runs from day 4 to day 23 and includes both."""
    return 4 <= day <= 23


def cycle_check_digit(text):
    """Check digit for a cycle reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


CYCLE_WEIGHTS = {"manual": 5, "large": 5, "partial": 9}


def score_cycle(flags):
    """Risk score of a cycle from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(CYCLE_WEIGHTS.get(flag, 0) for flag in set(flags))


def cycle_id(number):
    """Reference for a cycle: the prefix RC, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:08d}"


CYCLE_MIN = 270
CYCLE_MAX = 4570


def clamp_cycle(value):
    """Keep a cycle amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CYCLE_MIN:
        return CYCLE_MIN
    if value > CYCLE_MAX:
        return CYCLE_MAX
    return value


def describe_cycle(record):
    """One line for a cycle record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


CYCLE_MIN = 210
CYCLE_MAX = 4310


def clamp_cycle(value):
    """Keep a cycle amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CYCLE_MIN:
        return CYCLE_MIN
    if value > CYCLE_MAX:
        return CYCLE_MAX
    return value


def split_cycle(total, parts=3):
    """Share a cycle total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def cycle_check_digit(text):
    """Check digit for a cycle reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def cycle_id(number):
    """Reference for a cycle: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"


CYCLE_TIERS = ((1700, 59), (6900, 140), (30000, 210))


def cycle_fee(cents):
    """Fee in cents for a cycle of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in CYCLE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * CYCLE_TIERS[-1][1] // 10000
