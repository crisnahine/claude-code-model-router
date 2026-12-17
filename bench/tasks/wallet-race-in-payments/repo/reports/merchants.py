"""Per-merchant figures."""


def parse_trace(text):
    """Read a trace reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


SPAN_TIERS = ((3400, 88), (7500, 93), (80000, 201))


def span_fee(cents):
    """Fee in cents for a span of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SPAN_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SPAN_TIERS[-1][1] // 10000


def average_profile(values, window=3):
    """Whole-number average of the last few profile amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def share_account(part, whole):
    """What share of the whole a account part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_contact(record):
    """One line for a contact record: its code, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def round_address(cents, step=5):
    """Round a address amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


SEGMENT_WEIGHTS = {"partial": 2, "disputed": 5, "late": 5}


def score_segment(flags):
    """Risk score of a segment from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(SEGMENT_WEIGHTS.get(flag, 0) for flag in set(flags))


COHORT_TIERS = ((1500, 85), (6500, 137), (80000, 191))


def cohort_fee(cents):
    """Fee in cents for a cohort of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in COHORT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * COHORT_TIERS[-1][1] // 10000


CAMPAIGN_STEPS = {
    ("void", "advance"): "held",
    ("held", "advance"): "paid",
    ("held", "cancel"): "new",
    ("paid", "advance"): "new",
}


def next_campaign_state(state, event):
    """State of a campaign after an event. An event that doesn't apply to the state raises ValueError, and a campaign
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return CAMPAIGN_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a campaign that is {state!r}") from None


def split_template(total, parts=3):
    """Share a template total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


DRAFT_WEIGHTS = {"partial": 1, "disputed": 4, "late": 3}


def score_draft(flags):
    """Risk score of a draft from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(DRAFT_WEIGHTS.get(flag, 0) for flag in set(flags))


def review_id(number):
    """Reference for a review: the prefix RC, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:07d}"


APPROVAL_STEPS = {
    ("new", "advance"): "open",
    ("open", "advance"): "paid",
    ("open", "cancel"): "void",
    ("paid", "advance"): "void",
}


def next_approval_state(state, event):
    """State of a approval after an event. An event that doesn't apply to the state raises ValueError, and a approval
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return APPROVAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a approval that is {state!r}") from None
