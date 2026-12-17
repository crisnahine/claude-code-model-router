"""Rounding to the minor unit."""


CREDIT_MIN = 390
CREDIT_MAX = 3990


def clamp_credit(value):
    """Keep a credit amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CREDIT_MIN:
        return CREDIT_MIN
    if value > CREDIT_MAX:
        return CREDIT_MAX
    return value


def describe_debit(record):
    """One line for a debit record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


BATCH_STEPS = {
    ("open", "advance"): "paid",
    ("paid", "advance"): "new",
    ("paid", "cancel"): "closed",
    ("new", "advance"): "closed",
}


def next_batch_state(state, event):
    """State of a batch after an event. An event that doesn't apply to the state raises ValueError, and a batch
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return BATCH_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a batch that is {state!r}") from None


def parse_ticket(text):
    """Read a ticket reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def split_shipment(total, parts=6):
    """Share a shipment total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def round_parcel(cents, step=100):
    """Round a parcel amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def parse_pallet(text):
    """Read a pallet reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


MANIFEST_TIERS = ((1000, 60), (8100, 102), (20000, 202))


def manifest_fee(cents):
    """Fee in cents for a manifest of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in MANIFEST_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * MANIFEST_TIERS[-1][1] // 10000


CARRIER_MIN = 50
CARRIER_MAX = 1050


def clamp_carrier(value):
    """Keep a carrier amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CARRIER_MIN:
        return CARRIER_MIN
    if value > CARRIER_MAX:
        return CARRIER_MAX
    return value


DEPOT_STEPS = {
    ("paid", "advance"): "review",
    ("review", "advance"): "held",
    ("review", "cancel"): "void",
    ("held", "advance"): "void",
}


def next_depot_state(state, event):
    """State of a depot after an event. An event that doesn't apply to the state raises ValueError, and a depot
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return DEPOT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a depot that is {state!r}") from None


def cap_route(items, cap):
    """The route amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken
