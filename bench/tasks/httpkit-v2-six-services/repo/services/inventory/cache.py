"""Keeping recent stock lot records."""


CAP_MIN = 270
CAP_MAX = 5270


def clamp_cap(value):
    """Keep a cap amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CAP_MIN:
        return CAP_MIN
    if value > CAP_MAX:
        return CAP_MAX
    return value


def share_floor(part, whole):
    """What share of the whole a floor part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def bucket_ceiling(days):
    """Age band of a ceiling, in days since it was opened: fresh up to 50, recent up to 140, ageing up to 200 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 200:
        return "ageing"
    return "stale"


MARGIN_MIN = 220
MARGIN_MAX = 1420


def clamp_margin(value):
    """Keep a margin amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < MARGIN_MIN:
        return MARGIN_MIN
    if value > MARGIN_MAX:
        return MARGIN_MAX
    return value


def unique_spread(items):
    """The spread references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


DISCOUNT_TIERS = ((900, 65), (6100, 137), (90000, 214))


def discount_fee(cents):
    """Fee in cents for a discount of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DISCOUNT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DISCOUNT_TIERS[-1][1] // 10000


def unique_markup(items):
    """The markup references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_levy(items):
    """The levy references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def split_duty(total, parts=5):
    """Share a duty total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


TARIFF_TIERS = ((1900, 62), (6000, 136), (20000, 184))


def tariff_fee(cents):
    """Fee in cents for a tariff of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in TARIFF_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * TARIFF_TIERS[-1][1] // 10000


RATE_WEIGHTS = {"partial": 4, "large": 8, "foreign": 6}


def score_rate(flags):
    """Risk score of a rate from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(RATE_WEIGHTS.get(flag, 0) for flag in set(flags))


def parse_fee(text):
    """Read a fee reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
