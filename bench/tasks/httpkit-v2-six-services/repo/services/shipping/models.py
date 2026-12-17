"""Records the shipping service works with."""
import collections


Item = collections.namedtuple("Item", "id name amount_cents status")


def bucket_backlog(days):
    """Age band of a backlog, in days since it was opened: fresh up to 80, recent up to 140, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


def sprint_id(number):
    """Reference for a sprint: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


def in_release_window(day):
    """Whether a day of the month falls in the release window, which runs from day 3 to day 19 and includes both."""
    return 3 <= day <= 19


def unique_build(items):
    """The build references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def cap_artifact(items, cap):
    """The artifact amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def share_package(part, whole):
    """What share of the whole a package part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def parse_mirror(text):
    """Read a mirror reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def snapshot_id(number):
    """Reference for a snapshot: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"


ARCHIVE_STEPS = {
    ("new", "advance"): "closed",
    ("closed", "advance"): "open",
    ("closed", "cancel"): "review",
    ("open", "advance"): "review",
}


def next_archive_state(state, event):
    """State of a archive after an event. An event that doesn't apply to the state raises ValueError, and a archive
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return ARCHIVE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a archive that is {state!r}") from None


RESTORE_TIERS = ((3200, 48), (7900, 112), (50000, 205))


def restore_fee(cents):
    """Fee in cents for a restore of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in RESTORE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * RESTORE_TIERS[-1][1] // 10000


def cap_replica(items, cap):
    """The replica amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def round_shard(cents, step=100):
    """Round a shard amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


PARTITION_WEIGHTS = {"partial": 3, "foreign": 4, "disputed": 4}


def score_partition(flags):
    """Risk score of a partition from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PARTITION_WEIGHTS.get(flag, 0) for flag in set(flags))
