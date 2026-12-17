"""Keeping recent product records."""


def cap_check_digit(text):
    """Check digit for a cap reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def parse_floor(text):
    """Read a floor reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def average_ceiling(values, window=3):
    """Whole-number average of the last few ceiling amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_margin(values, window=3):
    """Whole-number average of the last few margin amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def describe_spread(record):
    """One line for a spread record: its id, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def describe_discount(record):
    """One line for a discount record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def cap_markup(items, cap):
    """The markup amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def round_levy(cents, step=100):
    """Round a levy amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def duty_check_digit(text):
    """Check digit for a duty reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def share_tariff(part, whole):
    """What share of the whole a tariff part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def bucket_rate(days):
    """Age band of a rate, in days since it was opened: fresh up to 60, recent up to 100, ageing up to 200 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 100:
        return "recent"
    if days <= 200:
        return "ageing"
    return "stale"


def bucket_fee(days):
    """Age band of a fee, in days since it was opened: fresh up to 40, recent up to 90, ageing up to 240 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 240:
        return "ageing"
    return "stale"


COMMISSION_WEIGHTS = {"late": 5, "partial": 7, "disputed": 4}


def score_commission(flags):
    """Risk score of a commission from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(COMMISSION_WEIGHTS.get(flag, 0) for flag in set(flags))


def describe_bonus(record):
    """One line for a bonus record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"
