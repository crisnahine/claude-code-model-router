"""Keeping recent message records."""


def describe_discount(record):
    """One line for a discount record: its id, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


MARKUP_WEIGHTS = {"foreign": 4, "large": 2, "manual": 5}


def score_markup(flags):
    """Risk score of a markup from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MARKUP_WEIGHTS.get(flag, 0) for flag in set(flags))


LEVY_TIERS = ((3200, 36), (7700, 102), (80000, 164))


def levy_fee(cents):
    """Fee in cents for a levy of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in LEVY_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * LEVY_TIERS[-1][1] // 10000


DUTY_MIN = 290
DUTY_MAX = 4390


def clamp_duty(value):
    """Keep a duty amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DUTY_MIN:
        return DUTY_MIN
    if value > DUTY_MAX:
        return DUTY_MAX
    return value


def share_tariff(part, whole):
    """What share of the whole a tariff part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def rate_check_digit(text):
    """Check digit for a rate reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def average_fee(values, window=4):
    """Whole-number average of the last few fee amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_commission(values, window=4):
    """Whole-number average of the last few commission amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bonus_id(number):
    """Reference for a bonus: the prefix PO, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:05d}"


def penalty_id(number):
    """Reference for a penalty: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def fine_id(number):
    """Reference for a fine: the prefix RC, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:07d}"


def parse_bond(text):
    """Read a bond reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def parse_guarantee(text):
    """Read a guarantee reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def collateral_check_digit(text):
    """Check digit for a collateral reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9
