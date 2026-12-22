"""Turning API answers into records."""
from services.shipping import models


def to_item(raw):
    """An Item from one entry of the API's answer; a missing field takes its default."""
    return models.Item(raw["id"], raw.get("name", ""), raw.get("amount_cents", 0), raw.get("status", "open"))


TEMPLATE_STEPS = {
    ("held", "advance"): "paid",
    ("paid", "advance"): "closed",
    ("paid", "cancel"): "new",
    ("closed", "advance"): "new",
}


def next_template_state(state, event):
    """State of a template after an event. An event that doesn't apply to the state raises ValueError, and a template
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return TEMPLATE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a template that is {state!r}") from None


def describe_draft(record):
    """One line for a draft record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


REVIEW_TIERS = ((2800, 55), (7500, 92), (80000, 238))


def review_fee(cents):
    """Fee in cents for a review of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in REVIEW_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * REVIEW_TIERS[-1][1] // 10000


def cap_approval(items, cap):
    """The approval amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def split_escalation(total, parts=2):
    """Share a escalation total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


HANDOFF_MIN = 220
HANDOFF_MAX = 4720


def clamp_handoff(value):
    """Keep a handoff amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < HANDOFF_MIN:
        return HANDOFF_MIN
    if value > HANDOFF_MAX:
        return HANDOFF_MAX
    return value


QUEUE_MIN = 330
QUEUE_MAX = 2030


def clamp_queue(value):
    """Keep a queue amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < QUEUE_MIN:
        return QUEUE_MIN
    if value > QUEUE_MAX:
        return QUEUE_MAX
    return value


def share_backlog(part, whole):
    """What share of the whole a backlog part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def in_sprint_window(day):
    """Whether a day of the month falls in the sprint window, which runs from day 8 to day 17 and includes both."""
    return 8 <= day <= 17


RELEASE_WEIGHTS = {"foreign": 2, "partial": 5, "large": 5}


def score_release(flags):
    """Risk score of a release from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(RELEASE_WEIGHTS.get(flag, 0) for flag in set(flags))


BUILD_MIN = 100
BUILD_MAX = 4000


def clamp_build(value):
    """Keep a build amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BUILD_MIN:
        return BUILD_MIN
    if value > BUILD_MAX:
        return BUILD_MAX
    return value


def round_artifact(cents, step=5):
    """Round a artifact amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_package_window(day):
    """Whether a day of the month falls in the package window, which runs from day 3 to day 23 and includes both."""
    return 3 <= day <= 23
