"""Report helpers for trial figures."""


def unique_trial(items):
    """The trial references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def describe_trial(record):
    """One line for a trial record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def share_trial(part, whole):
    """What share of the whole a trial part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_trial(part, whole):
    """What share of the whole a trial part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


TRIAL_MIN = 290
TRIAL_MAX = 2190


def clamp_trial(value):
    """Keep a trial amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TRIAL_MIN:
        return TRIAL_MIN
    if value > TRIAL_MAX:
        return TRIAL_MAX
    return value


TRIAL_MIN = 80
TRIAL_MAX = 1980


def clamp_trial(value):
    """Keep a trial amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TRIAL_MIN:
        return TRIAL_MIN
    if value > TRIAL_MAX:
        return TRIAL_MAX
    return value


def unique_trial(items):
    """The trial references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


TRIAL_STEPS = {
    ("paid", "advance"): "new",
    ("new", "advance"): "void",
    ("new", "cancel"): "review",
    ("void", "advance"): "review",
}


def next_trial_state(state, event):
    """State of a trial after an event. An event that doesn't apply to the state raises ValueError, and a trial
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return TRIAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a trial that is {state!r}") from None


def share_trial(part, whole):
    """What share of the whole a trial part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def trial_id(number):
    """Reference for a trial: the prefix RC, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:08d}"


def in_trial_window(day):
    """Whether a day of the month falls in the trial window, which runs from day 6 to day 19 and includes both."""
    return 6 <= day <= 19


def describe_trial(record):
    """One line for a trial record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def unique_trial(items):
    """The trial references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def split_trial(total, parts=4):
    """Share a trial total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
