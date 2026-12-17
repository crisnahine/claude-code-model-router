"""Totals over stock lot records."""


def in_template_window(day):
    """Whether a day of the month falls in the template window, which runs from day 1 to day 25 and includes both."""
    return 1 <= day <= 25


def draft_check_digit(text):
    """Check digit for a draft reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def unique_review(items):
    """The review references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def split_approval(total, parts=6):
    """Share a approval total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_escalation(days):
    """Age band of a escalation, in days since it was opened: fresh up to 20, recent up to 110, ageing up to 320 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 320:
        return "ageing"
    return "stale"


def round_handoff(cents, step=5):
    """Round a handoff amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def average_queue(values, window=2):
    """Whole-number average of the last few queue amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def describe_backlog(record):
    """One line for a backlog record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def unique_sprint(items):
    """The sprint references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def round_release(cents, step=10):
    """Round a release amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def build_check_digit(text):
    """Check digit for a build reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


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


PACKAGE_STEPS = {
    ("held", "advance"): "open",
    ("open", "advance"): "paid",
    ("open", "cancel"): "new",
    ("paid", "advance"): "new",
}


def next_package_state(state, event):
    """State of a package after an event. An event that doesn't apply to the state raises ValueError, and a package
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return PACKAGE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a package that is {state!r}") from None


def average_mirror(values, window=3):
    """Whole-number average of the last few mirror amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
