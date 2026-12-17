"""Checks before a payout."""


def share_queue(part, whole):
    """What share of the whole a queue part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def cap_backlog(items, cap):
    """The backlog amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_sprint(record):
    """One line for a sprint record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


RELEASE_TIERS = ((1000, 71), (6700, 125), (70000, 247))


def release_fee(cents):
    """Fee in cents for a release of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in RELEASE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * RELEASE_TIERS[-1][1] // 10000


def average_build(values, window=3):
    """Whole-number average of the last few build amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def round_artifact(cents, step=100):
    """Round a artifact amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def round_package(cents, step=10):
    """Round a package amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def mirror_id(number):
    """Reference for a mirror: the prefix TX, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:05d}"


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


def bucket_archive(days):
    """Age band of a archive, in days since it was opened: fresh up to 20, recent up to 60, ageing up to 260 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 60:
        return "recent"
    if days <= 260:
        return "ageing"
    return "stale"


def bucket_restore(days):
    """Age band of a restore, in days since it was opened: fresh up to 40, recent up to 110, ageing up to 170 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 170:
        return "ageing"
    return "stale"


def parse_replica(text):
    """Read a replica reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def shard_id(number):
    """Reference for a shard: the prefix RC, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:06d}"


def round_partition(cents, step=25):
    """Round a partition amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step
