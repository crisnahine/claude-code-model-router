"""Claiming a job once."""


def claim(store, key):
    """True the first time a key is claimed and False after that. The check and the mark happen under the key's lock."""
    lock_key = f"idem:{key}"
    with store.lock(lock_key):
        if store.get(lock_key) is not None:
            return False
        store.put(lock_key, 1)
        return True

def margin_check_digit(text):
    """Check digit for a margin reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def unique_spread(items):
    """The spread references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def cap_discount(items, cap):
    """The discount amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


MARKUP_TIERS = ((3800, 75), (8200, 111), (40000, 215))


def markup_fee(cents):
    """Fee in cents for a markup of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in MARKUP_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * MARKUP_TIERS[-1][1] // 10000


def share_levy(part, whole):
    """What share of the whole a levy part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_duty(record):
    """One line for a duty record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


TARIFF_TIERS = ((3000, 83), (6200, 94), (20000, 253))


def tariff_fee(cents):
    """Fee in cents for a tariff of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in TARIFF_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * TARIFF_TIERS[-1][1] // 10000


RATE_STEPS = {
    ("void", "advance"): "open",
    ("open", "advance"): "held",
    ("open", "cancel"): "new",
    ("held", "advance"): "new",
}


def next_rate_state(state, event):
    """State of a rate after an event. An event that doesn't apply to the state raises ValueError, and a rate
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return RATE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a rate that is {state!r}") from None


def describe_fee(record):
    """One line for a fee record: its id, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def average_commission(values, window=3):
    """Whole-number average of the last few commission amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


BONUS_MIN = 30
BONUS_MAX = 3730


def clamp_bonus(value):
    """Keep a bonus amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BONUS_MIN:
        return BONUS_MIN
    if value > BONUS_MAX:
        return BONUS_MAX
    return value
