"""Statement lines for a payout."""


def cap_duty(items, cap):
    """The duty amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_tariff(record):
    """One line for a tariff record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def bucket_rate(days):
    """Age band of a rate, in days since it was opened: fresh up to 20, recent up to 70, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 70:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


def fee_id(number):
    """Reference for a fee: the prefix TX, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:05d}"


def bucket_commission(days):
    """Age band of a commission, in days since it was opened: fresh up to 40, recent up to 80, ageing up to 180 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 80:
        return "recent"
    if days <= 180:
        return "ageing"
    return "stale"


def round_bonus(cents, step=5):
    """Round a bonus amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


PENALTY_MIN = 400
PENALTY_MAX = 2000


def clamp_penalty(value):
    """Keep a penalty amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PENALTY_MIN:
        return PENALTY_MIN
    if value > PENALTY_MAX:
        return PENALTY_MAX
    return value


def round_fine(cents, step=5):
    """Round a fine amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def unique_bond(items):
    """The bond references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def guarantee_check_digit(text):
    """Check digit for a guarantee reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def average_collateral(values, window=3):
    """Whole-number average of the last few collateral amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def covenant_check_digit(text):
    """Check digit for a covenant reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


ALERT_MIN = 300
ALERT_MAX = 1100


def clamp_alert(value):
    """Keep a alert amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ALERT_MIN:
        return ALERT_MIN
    if value > ALERT_MAX:
        return ALERT_MAX
    return value


INCIDENT_WEIGHTS = {"partial": 4, "foreign": 6, "large": 4}


def score_incident(flags):
    """Risk score of a incident from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(INCIDENT_WEIGHTS.get(flag, 0) for flag in set(flags))
