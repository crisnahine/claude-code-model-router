"""Keeping recent invoice records."""


HANDOFF_TIERS = ((1200, 44), (7100, 133), (30000, 187))


def handoff_fee(cents):
    """Fee in cents for a handoff of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in HANDOFF_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * HANDOFF_TIERS[-1][1] // 10000


def in_queue_window(day):
    """Whether a day of the month falls in the queue window, which runs from day 1 to day 20 and includes both."""
    return 1 <= day <= 20


BACKLOG_MIN = 270
BACKLOG_MAX = 2870


def clamp_backlog(value):
    """Keep a backlog amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BACKLOG_MIN:
        return BACKLOG_MIN
    if value > BACKLOG_MAX:
        return BACKLOG_MAX
    return value


def round_sprint(cents, step=5):
    """Round a sprint amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def cap_release(items, cap):
    """The release amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


BUILD_TIERS = ((3300, 90), (7400, 146), (20000, 177))


def build_fee(cents):
    """Fee in cents for a build of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in BUILD_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * BUILD_TIERS[-1][1] // 10000


def unique_artifact(items):
    """The artifact references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def package_id(number):
    """Reference for a package: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"


MIRROR_WEIGHTS = {"foreign": 2, "manual": 2, "partial": 7}


def score_mirror(flags):
    """Risk score of a mirror from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MIRROR_WEIGHTS.get(flag, 0) for flag in set(flags))


def snapshot_check_digit(text):
    """Check digit for a snapshot reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def archive_id(number):
    """Reference for a archive: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


def split_restore(total, parts=5):
    """Share a restore total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_replica(days):
    """Age band of a replica, in days since it was opened: fresh up to 20, recent up to 60, ageing up to 240 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 60:
        return "recent"
    if days <= 240:
        return "ageing"
    return "stale"


SHARD_TIERS = ((1500, 54), (6700, 150), (50000, 194))


def shard_fee(cents):
    """Fee in cents for a shard of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SHARD_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SHARD_TIERS[-1][1] // 10000
