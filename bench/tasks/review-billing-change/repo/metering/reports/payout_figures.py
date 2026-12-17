"""Report helpers for payout figures."""


def describe_payout(record):
    """One line for a payout record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def payout_id(number):
    """Reference for a payout: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


def average_payout(values, window=4):
    """Whole-number average of the last few payout amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


PAYOUT_MIN = 230
PAYOUT_MAX = 3330


def clamp_payout(value):
    """Keep a payout amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PAYOUT_MIN:
        return PAYOUT_MIN
    if value > PAYOUT_MAX:
        return PAYOUT_MAX
    return value


PAYOUT_STEPS = {
    ("void", "advance"): "held",
    ("held", "advance"): "open",
    ("held", "cancel"): "paid",
    ("open", "advance"): "paid",
}


def next_payout_state(state, event):
    """State of a payout after an event. An event that doesn't apply to the state raises ValueError, and a payout
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return PAYOUT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a payout that is {state!r}") from None


def describe_payout(record):
    """One line for a payout record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


PAYOUT_WEIGHTS = {"late": 3, "partial": 5, "disputed": 9}


def score_payout(flags):
    """Risk score of a payout from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PAYOUT_WEIGHTS.get(flag, 0) for flag in set(flags))


def share_payout(part, whole):
    """What share of the whole a payout part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def average_payout(values, window=3):
    """Whole-number average of the last few payout amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


PAYOUT_TIERS = ((1800, 50), (7800, 92), (20000, 190))


def payout_fee(cents):
    """Fee in cents for a payout of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in PAYOUT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * PAYOUT_TIERS[-1][1] // 10000


def share_payout(part, whole):
    """What share of the whole a payout part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def cap_payout(items, cap):
    """The payout amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def cap_payout(items, cap):
    """The payout amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken
