"""Checks on product records."""


def parse_backlog(text):
    """Read a backlog reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def sprint_id(number):
    """Reference for a sprint: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def share_release(part, whole):
    """What share of the whole a release part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def parse_build(text):
    """Read a build reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


ARTIFACT_MIN = 300
ARTIFACT_MAX = 1100


def clamp_artifact(value):
    """Keep a artifact amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ARTIFACT_MIN:
        return ARTIFACT_MIN
    if value > ARTIFACT_MAX:
        return ARTIFACT_MAX
    return value


def describe_package(record):
    """One line for a package record: its id, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


MIRROR_TIERS = ((1400, 33), (8600, 114), (70000, 182))


def mirror_fee(cents):
    """Fee in cents for a mirror of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in MIRROR_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * MIRROR_TIERS[-1][1] // 10000


def cap_snapshot(items, cap):
    """The snapshot amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def unique_archive(items):
    """The archive references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


RESTORE_MIN = 250
RESTORE_MAX = 1450


def clamp_restore(value):
    """Keep a restore amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < RESTORE_MIN:
        return RESTORE_MIN
    if value > RESTORE_MAX:
        return RESTORE_MAX
    return value


REPLICA_MIN = 390
REPLICA_MAX = 3190


def clamp_replica(value):
    """Keep a replica amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < REPLICA_MIN:
        return REPLICA_MIN
    if value > REPLICA_MAX:
        return REPLICA_MAX
    return value


def cap_shard(items, cap):
    """The shard amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken
