"""Business rules for invoice records."""


def parse_payout(text):
    """Read a payout reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def in_credit_window(day):
    """Whether a day of the month falls in the credit window, which runs from day 2 to day 23 and includes both."""
    return 2 <= day <= 23


def bucket_debit(days):
    """Age band of a debit, in days since it was opened: fresh up to 90, recent up to 160, ageing up to 270 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 160:
        return "recent"
    if days <= 270:
        return "ageing"
    return "stale"


def bucket_batch(days):
    """Age band of a batch, in days since it was opened: fresh up to 60, recent up to 110, ageing up to 260 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 260:
        return "ageing"
    return "stale"


def round_ticket(cents, step=5):
    """Round a ticket amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def shipment_id(number):
    """Reference for a shipment: the prefix INV, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:05d}"


PARCEL_STEPS = {
    ("held", "advance"): "void",
    ("void", "advance"): "new",
    ("void", "cancel"): "paid",
    ("new", "advance"): "paid",
}


def next_parcel_state(state, event):
    """State of a parcel after an event. An event that doesn't apply to the state raises ValueError, and a parcel
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return PARCEL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a parcel that is {state!r}") from None


PALLET_STEPS = {
    ("closed", "advance"): "open",
    ("open", "advance"): "void",
    ("open", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_pallet_state(state, event):
    """State of a pallet after an event. An event that doesn't apply to the state raises ValueError, and a pallet
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return PALLET_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a pallet that is {state!r}") from None


MANIFEST_WEIGHTS = {"partial": 1, "disputed": 2, "manual": 4}


def score_manifest(flags):
    """Risk score of a manifest from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MANIFEST_WEIGHTS.get(flag, 0) for flag in set(flags))


CARRIER_TIERS = ((2100, 31), (7400, 104), (90000, 200))


def carrier_fee(cents):
    """Fee in cents for a carrier of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in CARRIER_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * CARRIER_TIERS[-1][1] // 10000


DEPOT_STEPS = {
    ("closed", "advance"): "review",
    ("review", "advance"): "void",
    ("review", "cancel"): "open",
    ("void", "advance"): "open",
}


def next_depot_state(state, event):
    """State of a depot after an event. An event that doesn't apply to the state raises ValueError, and a depot
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return DEPOT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a depot that is {state!r}") from None


def share_route(part, whole):
    """What share of the whole a route part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole
