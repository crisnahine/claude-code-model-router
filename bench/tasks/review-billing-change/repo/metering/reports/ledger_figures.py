"""Report helpers for ledger figures."""


def ledger_id(number):
    """Reference for a ledger: the prefix RC, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:06d}"


def average_ledger(values, window=2):
    """Whole-number average of the last few ledger amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_ledger(text):
    """Read a ledger reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def cap_ledger(items, cap):
    """The ledger amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_ledger(record):
    """One line for a ledger record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


LEDGER_WEIGHTS = {"manual": 1, "late": 5, "disputed": 6}


def score_ledger(flags):
    """Risk score of a ledger from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(LEDGER_WEIGHTS.get(flag, 0) for flag in set(flags))


def describe_ledger(record):
    """One line for a ledger record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def describe_ledger(record):
    """One line for a ledger record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def ledger_id(number):
    """Reference for a ledger: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def unique_ledger(items):
    """The ledger references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def cap_ledger(items, cap):
    """The ledger amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def round_ledger(cents, step=10):
    """Round a ledger amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


LEDGER_MIN = 40
LEDGER_MAX = 3040


def clamp_ledger(value):
    """Keep a ledger amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < LEDGER_MIN:
        return LEDGER_MIN
    if value > LEDGER_MAX:
        return LEDGER_MAX
    return value
