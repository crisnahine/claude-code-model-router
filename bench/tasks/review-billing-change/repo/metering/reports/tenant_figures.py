"""Report helpers for tenant figures."""


def share_tenant(part, whole):
    """What share of the whole a tenant part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def cap_tenant(items, cap):
    """The tenant amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


TENANT_MIN = 70
TENANT_MAX = 2770


def clamp_tenant(value):
    """Keep a tenant amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TENANT_MIN:
        return TENANT_MIN
    if value > TENANT_MAX:
        return TENANT_MAX
    return value


def bucket_tenant(days):
    """Age band of a tenant, in days since it was opened: fresh up to 70, recent up to 160, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 70:
        return "fresh"
    if days <= 160:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


def describe_tenant(record):
    """One line for a tenant record: its id, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def in_tenant_window(day):
    """Whether a day of the month falls in the tenant window, which runs from day 4 to day 21 and includes both."""
    return 4 <= day <= 21


TENANT_STEPS = {
    ("review", "advance"): "open",
    ("open", "advance"): "closed",
    ("open", "cancel"): "paid",
    ("closed", "advance"): "paid",
}


def next_tenant_state(state, event):
    """State of a tenant after an event. An event that doesn't apply to the state raises ValueError, and a tenant
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return TENANT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a tenant that is {state!r}") from None


def describe_tenant(record):
    """One line for a tenant record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def unique_tenant(items):
    """The tenant references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


TENANT_WEIGHTS = {"disputed": 5, "partial": 3, "manual": 4}


def score_tenant(flags):
    """Risk score of a tenant from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(TENANT_WEIGHTS.get(flag, 0) for flag in set(flags))


def unique_tenant(items):
    """The tenant references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_tenant(values, window=4):
    """Whole-number average of the last few tenant amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


TENANT_STEPS = {
    ("paid", "advance"): "held",
    ("held", "advance"): "review",
    ("held", "cancel"): "closed",
    ("review", "advance"): "closed",
}


def next_tenant_state(state, event):
    """State of a tenant after an event. An event that doesn't apply to the state raises ValueError, and a tenant
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return TENANT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a tenant that is {state!r}") from None
