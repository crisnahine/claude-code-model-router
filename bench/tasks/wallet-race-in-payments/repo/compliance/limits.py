"""Limits set by rules."""


def describe_draft(record):
    """One line for a draft record: its id, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


REVIEW_STEPS = {
    ("review", "advance"): "paid",
    ("paid", "advance"): "void",
    ("paid", "cancel"): "open",
    ("void", "advance"): "open",
}


def next_review_state(state, event):
    """State of a review after an event. An event that doesn't apply to the state raises ValueError, and a review
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return REVIEW_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a review that is {state!r}") from None


APPROVAL_MIN = 130
APPROVAL_MAX = 3830


def clamp_approval(value):
    """Keep a approval amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < APPROVAL_MIN:
        return APPROVAL_MIN
    if value > APPROVAL_MAX:
        return APPROVAL_MAX
    return value


def describe_escalation(record):
    """One line for a escalation record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def handoff_id(number):
    """Reference for a handoff: the prefix RC, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:05d}"


def share_queue(part, whole):
    """What share of the whole a queue part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


BACKLOG_WEIGHTS = {"large": 5, "manual": 4, "disputed": 4}


def score_backlog(flags):
    """Risk score of a backlog from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(BACKLOG_WEIGHTS.get(flag, 0) for flag in set(flags))


def round_sprint(cents, step=50):
    """Round a sprint amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_release_window(day):
    """Whether a day of the month falls in the release window, which runs from day 6 to day 22 and includes both."""
    return 6 <= day <= 22


def split_build(total, parts=4):
    """Share a build total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


ARTIFACT_WEIGHTS = {"disputed": 4, "late": 7, "large": 7}


def score_artifact(flags):
    """Risk score of a artifact from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ARTIFACT_WEIGHTS.get(flag, 0) for flag in set(flags))


PACKAGE_TIERS = ((1500, 51), (7200, 103), (20000, 228))


def package_fee(cents):
    """Fee in cents for a package of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in PACKAGE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * PACKAGE_TIERS[-1][1] // 10000


def describe_mirror(record):
    """One line for a mirror record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"
