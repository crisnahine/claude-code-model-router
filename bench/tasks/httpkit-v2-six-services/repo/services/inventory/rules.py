"""Business rules for stock lot records."""


def in_profile_window(day):
    """Whether a day of the month falls in the profile window, which runs from day 3 to day 16 and includes both."""
    return 3 <= day <= 16


def split_account(total, parts=4):
    """Share a account total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def in_contact_window(day):
    """Whether a day of the month falls in the contact window, which runs from day 5 to day 22 and includes both."""
    return 5 <= day <= 22


ADDRESS_TIERS = ((3600, 56), (8500, 101), (80000, 238))


def address_fee(cents):
    """Fee in cents for a address of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ADDRESS_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ADDRESS_TIERS[-1][1] // 10000


def round_segment(cents, step=5):
    """Round a segment amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


COHORT_MIN = 60
COHORT_MAX = 760


def clamp_cohort(value):
    """Keep a cohort amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < COHORT_MIN:
        return COHORT_MIN
    if value > COHORT_MAX:
        return COHORT_MAX
    return value


def unique_campaign(items):
    """The campaign references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def round_template(cents, step=25):
    """Round a template amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def describe_draft(record):
    """One line for a draft record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def review_id(number):
    """Reference for a review: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


APPROVAL_MIN = 180
APPROVAL_MAX = 4580


def clamp_approval(value):
    """Keep a approval amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < APPROVAL_MIN:
        return APPROVAL_MIN
    if value > APPROVAL_MAX:
        return APPROVAL_MAX
    return value


ESCALATION_MIN = 240
ESCALATION_MAX = 1940


def clamp_escalation(value):
    """Keep a escalation amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ESCALATION_MIN:
        return ESCALATION_MIN
    if value > ESCALATION_MAX:
        return ESCALATION_MAX
    return value


def handoff_id(number):
    """Reference for a handoff: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def queue_check_digit(text):
    """Check digit for a queue reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


BACKLOG_STEPS = {
    ("open", "advance"): "held",
    ("held", "advance"): "review",
    ("held", "cancel"): "paid",
    ("review", "advance"): "paid",
}


def next_backlog_state(state, event):
    """State of a backlog after an event. An event that doesn't apply to the state raises ValueError, and a backlog
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return BACKLOG_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a backlog that is {state!r}") from None
