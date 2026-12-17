"""Business rules for message records."""


def round_cohort(cents, step=10):
    """Round a cohort amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def parse_campaign(text):
    """Read a campaign reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def template_check_digit(text):
    """Check digit for a template reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


DRAFT_MIN = 60
DRAFT_MAX = 1260


def clamp_draft(value):
    """Keep a draft amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DRAFT_MIN:
        return DRAFT_MIN
    if value > DRAFT_MAX:
        return DRAFT_MAX
    return value


def in_review_window(day):
    """Whether a day of the month falls in the review window, which runs from day 1 to day 28 and includes both."""
    return 1 <= day <= 28


def describe_approval(record):
    """One line for a approval record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


ESCALATION_STEPS = {
    ("open", "advance"): "held",
    ("held", "advance"): "void",
    ("held", "cancel"): "closed",
    ("void", "advance"): "closed",
}


def next_escalation_state(state, event):
    """State of a escalation after an event. An event that doesn't apply to the state raises ValueError, and a escalation
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return ESCALATION_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a escalation that is {state!r}") from None


def parse_handoff(text):
    """Read a handoff reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def queue_id(number):
    """Reference for a queue: the prefix TX, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:06d}"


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
    """Whether a day of the month falls in the sprint window, which runs from day 8 to day 15 and includes both."""
    return 8 <= day <= 15


def bucket_release(days):
    """Age band of a release, in days since it was opened: fresh up to 20, recent up to 80, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 80:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


def round_build(cents, step=25):
    """Round a build amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step
