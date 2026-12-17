"""Totals over message records."""


def handoff_id(number):
    """Reference for a handoff: the prefix TX, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:06d}"


def unique_queue(items):
    """The queue references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_backlog(items):
    """The backlog references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def in_sprint_window(day):
    """Whether a day of the month falls in the sprint window, which runs from day 8 to day 19 and includes both."""
    return 8 <= day <= 19


RELEASE_STEPS = {
    ("new", "advance"): "closed",
    ("closed", "advance"): "void",
    ("closed", "cancel"): "review",
    ("void", "advance"): "review",
}


def next_release_state(state, event):
    """State of a release after an event. An event that doesn't apply to the state raises ValueError, and a release
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return RELEASE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a release that is {state!r}") from None


def bucket_build(days):
    """Age band of a build, in days since it was opened: fresh up to 60, recent up to 120, ageing up to 350 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 350:
        return "ageing"
    return "stale"


ARTIFACT_MIN = 30
ARTIFACT_MAX = 4630


def clamp_artifact(value):
    """Keep a artifact amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ARTIFACT_MIN:
        return ARTIFACT_MIN
    if value > ARTIFACT_MAX:
        return ARTIFACT_MAX
    return value


def share_package(part, whole):
    """What share of the whole a package part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def mirror_id(number):
    """Reference for a mirror: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


def snapshot_check_digit(text):
    """Check digit for a snapshot reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def parse_archive(text):
    """Read a archive reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


RESTORE_WEIGHTS = {"large": 2, "partial": 7, "late": 4}


def score_restore(flags):
    """Risk score of a restore from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(RESTORE_WEIGHTS.get(flag, 0) for flag in set(flags))


REPLICA_STEPS = {
    ("open", "advance"): "closed",
    ("closed", "advance"): "new",
    ("closed", "cancel"): "paid",
    ("new", "advance"): "paid",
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
