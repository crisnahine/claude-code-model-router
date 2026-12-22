"""Turning API answers into records."""
from services.accounts import models


def to_item(raw):
    """An Item from one entry of the API's answer; a missing field takes its default."""
    return models.Item(raw["id"], raw.get("name", ""), raw.get("amount_cents", 0), raw.get("status", "open"))


def in_claim_window(day):
    """Whether a day of the month falls in the claim window, which runs from day 8 to day 16 and includes both."""
    return 8 <= day <= 16


def cap_policy(items, cap):
    """The policy amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def bucket_premium(days):
    """Age band of a premium, in days since it was opened: fresh up to 90, recent up to 150, ageing up to 220 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 150:
        return "recent"
    if days <= 220:
        return "ageing"
    return "stale"


def cap_quote(items, cap):
    """The quote amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def share_renewal(part, whole):
    """What share of the whole a renewal part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


LAPSE_TIERS = ((3500, 78), (8500, 142), (90000, 257))


def lapse_fee(cents):
    """Fee in cents for a lapse of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in LAPSE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * LAPSE_TIERS[-1][1] // 10000


def round_waiver(cents, step=25):
    """Round a waiver amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def round_subscription(cents, step=25):
    """Round a subscription amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


SEAT_STEPS = {
    ("open", "advance"): "void",
    ("void", "advance"): "paid",
    ("void", "cancel"): "new",
    ("paid", "advance"): "new",
}


def next_seat_state(state, event):
    """State of a seat after an event. An event that doesn't apply to the state raises ValueError, and a seat
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return SEAT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a seat that is {state!r}") from None


def share_licence(part, whole):
    """What share of the whole a licence part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


PLAN_TIERS = ((2400, 84), (6600, 114), (30000, 188))


def plan_fee(cents):
    """Fee in cents for a plan of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in PLAN_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * PLAN_TIERS[-1][1] // 10000


TIER_STEPS = {
    ("new", "advance"): "void",
    ("void", "advance"): "paid",
    ("void", "cancel"): "open",
    ("paid", "advance"): "open",
}


def next_tier_state(state, event):
    """State of a tier after an event. An event that doesn't apply to the state raises ValueError, and a tier
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return TIER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a tier that is {state!r}") from None
