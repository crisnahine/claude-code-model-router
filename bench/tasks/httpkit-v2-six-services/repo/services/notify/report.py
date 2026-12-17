"""Report lines for message records."""


def cap_trace(items, cap):
    """The trace amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def span_id(number):
    """Reference for a span: the prefix TX, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:06d}"


def split_profile(total, parts=3):
    """Share a profile total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


ACCOUNT_TIERS = ((2000, 40), (6600, 140), (90000, 215))


def account_fee(cents):
    """Fee in cents for a account of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ACCOUNT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ACCOUNT_TIERS[-1][1] // 10000


def split_contact(total, parts=4):
    """Share a contact total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_address(days):
    """Age band of a address, in days since it was opened: fresh up to 20, recent up to 110, ageing up to 140 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 140:
        return "ageing"
    return "stale"


def unique_segment(items):
    """The segment references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def describe_cohort(record):
    """One line for a cohort record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def cap_campaign(items, cap):
    """The campaign amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def bucket_template(days):
    """Age band of a template, in days since it was opened: fresh up to 60, recent up to 130, ageing up to 270 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 270:
        return "ageing"
    return "stale"


def draft_id(number):
    """Reference for a draft: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def average_review(values, window=3):
    """Whole-number average of the last few review amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


APPROVAL_STEPS = {
    ("open", "advance"): "held",
    ("held", "advance"): "closed",
    ("held", "cancel"): "void",
    ("closed", "advance"): "void",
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
