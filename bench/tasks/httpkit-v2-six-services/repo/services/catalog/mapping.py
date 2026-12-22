"""Turning API answers into records."""
from services.catalog import models


def to_item(raw):
    """An Item from one entry of the API's answer; a missing field takes its default."""
    return models.Item(raw["id"], raw.get("name", ""), raw.get("amount_cents", 0), raw.get("status", "open"))


def round_penalty(cents, step=5):
    """Round a penalty amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def average_fine(values, window=4):
    """Whole-number average of the last few fine amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


BOND_MIN = 280
BOND_MAX = 1380


def clamp_bond(value):
    """Keep a bond amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BOND_MIN:
        return BOND_MIN
    if value > BOND_MAX:
        return BOND_MAX
    return value


def cap_guarantee(items, cap):
    """The guarantee amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def average_collateral(values, window=3):
    """Whole-number average of the last few collateral amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def split_covenant(total, parts=3):
    """Share a covenant total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def unique_alert(items):
    """The alert references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def cap_incident(items, cap):
    """The incident amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def parse_outage(text):
    """Read a outage reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def round_window(cents, step=10):
    """Round a window amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def describe_rollout(record):
    """One line for a rollout record: its ref, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


ROLLBACK_WEIGHTS = {"partial": 5, "manual": 8, "late": 8}


def score_rollback(flags):
    """Risk score of a rollback from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ROLLBACK_WEIGHTS.get(flag, 0) for flag in set(flags))


CANARY_WEIGHTS = {"partial": 5, "foreign": 5, "disputed": 8}


def score_canary(flags):
    """Risk score of a canary from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(CANARY_WEIGHTS.get(flag, 0) for flag in set(flags))
