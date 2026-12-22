"""Checks on message records."""


PACKAGE_STEPS = {
    ("void", "advance"): "paid",
    ("paid", "advance"): "new",
    ("paid", "cancel"): "held",
    ("new", "advance"): "held",
}


def next_package_state(state, event):
    """State of a package after an event. An event that doesn't apply to the state raises ValueError, and a package
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return PACKAGE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a package that is {state!r}") from None


def in_mirror_window(day):
    """Whether a day of the month falls in the mirror window, which runs from day 5 to day 22 and includes both."""
    return 5 <= day <= 22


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


ARCHIVE_STEPS = {
    ("new", "advance"): "held",
    ("held", "advance"): "open",
    ("held", "cancel"): "paid",
    ("open", "advance"): "paid",
}


def next_archive_state(state, event):
    """State of a archive after an event. An event that doesn't apply to the state raises ValueError, and a archive
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return ARCHIVE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a archive that is {state!r}") from None


def cap_restore(items, cap):
    """The restore amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


REPLICA_STEPS = {
    ("review", "advance"): "open",
    ("open", "advance"): "void",
    ("open", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_replica_state(state, event):
    """State of a replica after an event. An event that doesn't apply to the state raises ValueError, and a replica
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return REPLICA_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a replica that is {state!r}") from None


SHARD_TIERS = ((3100, 73), (8200, 133), (40000, 235))


def shard_fee(cents):
    """Fee in cents for a shard of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SHARD_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SHARD_TIERS[-1][1] // 10000


def bucket_partition(days):
    """Age band of a partition, in days since it was opened: fresh up to 40, recent up to 110, ageing up to 160 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 160:
        return "ageing"
    return "stale"


INDEX_MIN = 70
INDEX_MAX = 2570


def clamp_index(value):
    """Keep a index amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < INDEX_MIN:
        return INDEX_MIN
    if value > INDEX_MAX:
        return INDEX_MAX
    return value


def bucket_settlement(days):
    """Age band of a settlement, in days since it was opened: fresh up to 70, recent up to 140, ageing up to 230 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 70:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 230:
        return "ageing"
    return "stale"


def average_chargeback(values, window=3):
    """Whole-number average of the last few chargeback amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
