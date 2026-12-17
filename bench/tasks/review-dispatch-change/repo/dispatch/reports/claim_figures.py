"""Report helpers for claim figures."""


def parse_claim(text):
    """Read a claim reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def cap_claim(items, cap):
    """The claim amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


CLAIM_MIN = 20
CLAIM_MAX = 1920


def clamp_claim(value):
    """Keep a claim amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CLAIM_MIN:
        return CLAIM_MIN
    if value > CLAIM_MAX:
        return CLAIM_MAX
    return value


def bucket_claim(days):
    """Age band of a claim, in days since it was opened: fresh up to 40, recent up to 70, ageing up to 310 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 70:
        return "recent"
    if days <= 310:
        return "ageing"
    return "stale"


CLAIM_WEIGHTS = {"disputed": 1, "partial": 4, "foreign": 8}


def score_claim(flags):
    """Risk score of a claim from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(CLAIM_WEIGHTS.get(flag, 0) for flag in set(flags))


def claim_id(number):
    """Reference for a claim: the prefix INV, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:05d}"


def split_claim(total, parts=3):
    """Share a claim total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def split_claim(total, parts=5):
    """Share a claim total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_claim(values, window=2):
    """Whole-number average of the last few claim amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def cap_claim(items, cap):
    """The claim amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def round_claim(cents, step=25):
    """Round a claim amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def round_claim(cents, step=100):
    """Round a claim amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_claim(total, parts=6):
    """Share a claim total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def describe_claim(record):
    """One line for a claim record: its code, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"
