"""Report helpers for usage figures."""


def bucket_usage(days):
    """Age band of a usage, in days since it was opened: fresh up to 90, recent up to 160, ageing up to 240 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 160:
        return "recent"
    if days <= 240:
        return "ageing"
    return "stale"


USAGE_TIERS = ((3100, 69), (8700, 93), (50000, 207))


def usage_fee(cents):
    """Fee in cents for a usage of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in USAGE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * USAGE_TIERS[-1][1] // 10000


def in_usage_window(day):
    """Whether a day of the month falls in the usage window, which runs from day 4 to day 25 and includes both."""
    return 4 <= day <= 25


def usage_check_digit(text):
    """Check digit for a usage reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def describe_usage(record):
    """One line for a usage record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def share_usage(part, whole):
    """What share of the whole a usage part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def round_usage(cents, step=10):
    """Round a usage amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def average_usage(values, window=2):
    """Whole-number average of the last few usage amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bucket_usage(days):
    """Age band of a usage, in days since it was opened: fresh up to 20, recent up to 60, ageing up to 150 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 60:
        return "recent"
    if days <= 150:
        return "ageing"
    return "stale"


def usage_id(number):
    """Reference for a usage: the prefix TX, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:07d}"


USAGE_MIN = 200
USAGE_MAX = 3500


def clamp_usage(value):
    """Keep a usage amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < USAGE_MIN:
        return USAGE_MIN
    if value > USAGE_MAX:
        return USAGE_MAX
    return value


USAGE_WEIGHTS = {"manual": 3, "partial": 3, "large": 8}


def score_usage(flags):
    """Risk score of a usage from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(USAGE_WEIGHTS.get(flag, 0) for flag in set(flags))


def usage_check_digit(text):
    """Check digit for a usage reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def unique_usage(items):
    """The usage references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
