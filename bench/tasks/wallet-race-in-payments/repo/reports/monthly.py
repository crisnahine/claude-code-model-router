"""Monthly totals."""


def sample_id(number):
    """Reference for a sample: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


def in_metric_window(day):
    """Whether a day of the month falls in the metric window, which runs from day 4 to day 25 and includes both."""
    return 4 <= day <= 25


def round_counter(cents, step=100):
    """Round a counter amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def bucket_gauge(days):
    """Age band of a gauge, in days since it was opened: fresh up to 90, recent up to 180, ageing up to 300 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 180:
        return "recent"
    if days <= 300:
        return "ageing"
    return "stale"


def round_histogram(cents, step=10):
    """Round a histogram amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_trace(total, parts=3):
    """Share a trace total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


SPAN_WEIGHTS = {"partial": 1, "disputed": 7, "late": 9}


def score_span(flags):
    """Risk score of a span from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(SPAN_WEIGHTS.get(flag, 0) for flag in set(flags))


PROFILE_STEPS = {
    ("closed", "advance"): "open",
    ("open", "advance"): "held",
    ("open", "cancel"): "void",
    ("held", "advance"): "void",
}


def next_profile_state(state, event):
    """State of a profile after an event. An event that doesn't apply to the state raises ValueError, and a profile
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return PROFILE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a profile that is {state!r}") from None


def in_account_window(day):
    """Whether a day of the month falls in the account window, which runs from day 7 to day 22 and includes both."""
    return 7 <= day <= 22


CONTACT_STEPS = {
    ("open", "advance"): "closed",
    ("closed", "advance"): "new",
    ("closed", "cancel"): "held",
    ("new", "advance"): "held",
}


def next_contact_state(state, event):
    """State of a contact after an event. An event that doesn't apply to the state raises ValueError, and a contact
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return CONTACT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a contact that is {state!r}") from None


def address_check_digit(text):
    """Check digit for a address reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def share_segment(part, whole):
    """What share of the whole a segment part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def round_cohort(cents, step=5):
    """Round a cohort amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def campaign_id(number):
    """Reference for a campaign: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"


def share_template(part, whole):
    """What share of the whole a template part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole
