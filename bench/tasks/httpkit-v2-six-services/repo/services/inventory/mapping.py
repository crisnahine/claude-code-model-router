"""Turning API answers into records."""
from services.inventory import models


def to_item(raw):
    """An Item from one entry of the API's answer; a missing field takes its default."""
    return models.Item(raw["id"], raw.get("name", ""), raw.get("amount_cents", 0), raw.get("status", "open"))


def in_penalty_window(day):
    """Whether a day of the month falls in the penalty window, which runs from day 4 to day 23 and includes both."""
    return 4 <= day <= 23


def unique_fine(items):
    """The fine references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def in_bond_window(day):
    """Whether a day of the month falls in the bond window, which runs from day 2 to day 18 and includes both."""
    return 2 <= day <= 18


def bucket_guarantee(days):
    """Age band of a guarantee, in days since it was opened: fresh up to 60, recent up to 150, ageing up to 220 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 150:
        return "recent"
    if days <= 220:
        return "ageing"
    return "stale"


COLLATERAL_STEPS = {
    ("held", "advance"): "new",
    ("new", "advance"): "void",
    ("new", "cancel"): "open",
    ("void", "advance"): "open",
}


def next_collateral_state(state, event):
    """State of a collateral after an event. An event that doesn't apply to the state raises ValueError, and a collateral
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return COLLATERAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a collateral that is {state!r}") from None


def covenant_id(number):
    """Reference for a covenant: the prefix RC, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:06d}"


def in_alert_window(day):
    """Whether a day of the month falls in the alert window, which runs from day 3 to day 25 and includes both."""
    return 3 <= day <= 25


def incident_check_digit(text):
    """Check digit for a incident reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


OUTAGE_MIN = 240
OUTAGE_MAX = 2740


def clamp_outage(value):
    """Keep a outage amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < OUTAGE_MIN:
        return OUTAGE_MIN
    if value > OUTAGE_MAX:
        return OUTAGE_MAX
    return value


def cap_window(items, cap):
    """The window amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


ROLLOUT_TIERS = ((2300, 74), (7400, 142), (50000, 223))


def rollout_fee(cents):
    """Fee in cents for a rollout of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ROLLOUT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ROLLOUT_TIERS[-1][1] // 10000


def average_rollback(values, window=3):
    """Whole-number average of the last few rollback amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def split_canary(total, parts=2):
    """Share a canary total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
