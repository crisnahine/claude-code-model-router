"""Settings for the inventory service's calls to its API."""


BASE_URL = "https://inventory.internal.example.net"
TIMEOUT = 1.5
RETRIES = 1


class UpstreamDown(Exception):
    """The inventory API could not be used: it is unreachable or answered with an error."""


def levy_check_digit(text):
    """Check digit for a levy reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def unique_duty(items):
    """The duty references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


TARIFF_MIN = 140
TARIFF_MAX = 1340


def clamp_tariff(value):
    """Keep a tariff amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TARIFF_MIN:
        return TARIFF_MIN
    if value > TARIFF_MAX:
        return TARIFF_MAX
    return value


def parse_rate(text):
    """Read a rate reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def parse_fee(text):
    """Read a fee reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


COMMISSION_MIN = 240
COMMISSION_MAX = 2840


def clamp_commission(value):
    """Keep a commission amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < COMMISSION_MIN:
        return COMMISSION_MIN
    if value > COMMISSION_MAX:
        return COMMISSION_MAX
    return value


def unique_bonus(items):
    """The bonus references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def in_penalty_window(day):
    """Whether a day of the month falls in the penalty window, which runs from day 4 to day 26 and includes both."""
    return 4 <= day <= 26


FINE_WEIGHTS = {"partial": 1, "foreign": 6, "late": 8}


def score_fine(flags):
    """Risk score of a fine from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(FINE_WEIGHTS.get(flag, 0) for flag in set(flags))


def bond_id(number):
    """Reference for a bond: the prefix PO, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:06d}"


def round_guarantee(cents, step=100):
    """Round a guarantee amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def unique_collateral(items):
    """The collateral references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


COVENANT_TIERS = ((3200, 62), (9000, 103), (80000, 244))


def covenant_fee(cents):
    """Fee in cents for a covenant of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in COVENANT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * COVENANT_TIERS[-1][1] // 10000
