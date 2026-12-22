"""Rate tables and their ages."""


def exchange_check_digit(text):
    """Check digit for a exchange reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


WARRANTY_MIN = 240
WARRANTY_MAX = 4340


def clamp_warranty(value):
    """Keep a warranty amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < WARRANTY_MIN:
        return WARRANTY_MIN
    if value > WARRANTY_MAX:
        return WARRANTY_MAX
    return value


def average_claim(values, window=2):
    """Whole-number average of the last few claim amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bucket_policy(days):
    """Age band of a policy, in days since it was opened: fresh up to 20, recent up to 60, ageing up to 190 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 60:
        return "recent"
    if days <= 190:
        return "ageing"
    return "stale"


def bucket_premium(days):
    """Age band of a premium, in days since it was opened: fresh up to 90, recent up to 150, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 150:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


QUOTE_MIN = 280
QUOTE_MAX = 3280


def clamp_quote(value):
    """Keep a quote amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < QUOTE_MIN:
        return QUOTE_MIN
    if value > QUOTE_MAX:
        return QUOTE_MAX
    return value


def bucket_renewal(days):
    """Age band of a renewal, in days since it was opened: fresh up to 80, recent up to 130, ageing up to 340 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 340:
        return "ageing"
    return "stale"


def unique_lapse(items):
    """The lapse references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def parse_waiver(text):
    """Read a waiver reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def unique_subscription(items):
    """The subscription references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def in_seat_window(day):
    """Whether a day of the month falls in the seat window, which runs from day 6 to day 17 and includes both."""
    return 6 <= day <= 17


LICENCE_TIERS = ((3800, 28), (7200, 113), (20000, 195))


def licence_fee(cents):
    """Fee in cents for a licence of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in LICENCE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * LICENCE_TIERS[-1][1] // 10000
