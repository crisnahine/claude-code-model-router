"""Report helpers for discount figures."""


def average_discount(values, window=3):
    """Whole-number average of the last few discount amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_discount(values, window=4):
    """Whole-number average of the last few discount amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


DISCOUNT_WEIGHTS = {"disputed": 3, "foreign": 4, "large": 6}


def score_discount(flags):
    """Risk score of a discount from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(DISCOUNT_WEIGHTS.get(flag, 0) for flag in set(flags))


def unique_discount(items):
    """The discount references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def discount_id(number):
    """Reference for a discount: the prefix RC, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:07d}"


def parse_discount(text):
    """Read a discount reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


DISCOUNT_WEIGHTS = {"large": 4, "manual": 8, "partial": 6}


def score_discount(flags):
    """Risk score of a discount from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(DISCOUNT_WEIGHTS.get(flag, 0) for flag in set(flags))


def describe_discount(record):
    """One line for a discount record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def unique_discount(items):
    """The discount references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def round_discount(cents, step=5):
    """Round a discount amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def discount_id(number):
    """Reference for a discount: the prefix RC, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:06d}"


def bucket_discount(days):
    """Age band of a discount, in days since it was opened: fresh up to 50, recent up to 80, ageing up to 200 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 80:
        return "recent"
    if days <= 200:
        return "ageing"
    return "stale"


def split_discount(total, parts=6):
    """Share a discount total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def parse_discount(text):
    """Read a discount reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
