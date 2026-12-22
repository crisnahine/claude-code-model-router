"""Exception listings."""


ADDRESS_STEPS = {
    ("closed", "advance"): "new",
    ("new", "advance"): "void",
    ("new", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_address_state(state, event):
    """State of a address after an event. An event that doesn't apply to the state raises ValueError, and a address
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return ADDRESS_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a address that is {state!r}") from None


def segment_id(number):
    """Reference for a segment: the prefix RC, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:05d}"


def parse_cohort(text):
    """Read a cohort reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def describe_campaign(record):
    """One line for a campaign record: its id, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def template_check_digit(text):
    """Check digit for a template reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def share_draft(part, whole):
    """What share of the whole a draft part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_review(part, whole):
    """What share of the whole a review part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def average_approval(values, window=4):
    """Whole-number average of the last few approval amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def escalation_check_digit(text):
    """Check digit for a escalation reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def handoff_id(number):
    """Reference for a handoff: the prefix INV, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:05d}"


QUEUE_STEPS = {
    ("held", "advance"): "closed",
    ("closed", "advance"): "paid",
    ("closed", "cancel"): "open",
    ("paid", "advance"): "open",
}


def next_queue_state(state, event):
    """State of a queue after an event. An event that doesn't apply to the state raises ValueError, and a queue
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return QUEUE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a queue that is {state!r}") from None


def backlog_id(number):
    """Reference for a backlog: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def describe_sprint(record):
    """One line for a sprint record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"
