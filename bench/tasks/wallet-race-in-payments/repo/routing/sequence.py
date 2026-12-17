"""Sequence numbers per lane."""


def next_number(store, lane):
    """The next sequence number of a lane. The counter is read and written under the lane's own lock."""
    key = f"seq:{lane}"
    with store.lock(key):
        current = store.get(key) or 0
        store.put(key, current + 1)
        return current + 1


def peek_number(store, lane):
    """The last number handed out for a lane, 0 when it has given none."""
    return store.get(f"seq:{lane}") or 0

def round_seat(cents, step=50):
    """Round a seat amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


LICENCE_MIN = 80
LICENCE_MAX = 880


def clamp_licence(value):
    """Keep a licence amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < LICENCE_MIN:
        return LICENCE_MIN
    if value > LICENCE_MAX:
        return LICENCE_MAX
    return value


PLAN_MIN = 340
PLAN_MAX = 3140


def clamp_plan(value):
    """Keep a plan amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PLAN_MIN:
        return PLAN_MIN
    if value > PLAN_MAX:
        return PLAN_MAX
    return value


def bucket_tier(days):
    """Age band of a tier, in days since it was opened: fresh up to 20, recent up to 60, ageing up to 320 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 60:
        return "recent"
    if days <= 320:
        return "ageing"
    return "stale"


ADDON_TIERS = ((1000, 81), (6800, 125), (40000, 216))


def addon_fee(cents):
    """Fee in cents for a addon of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ADDON_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ADDON_TIERS[-1][1] // 10000


def round_trial(cents, step=25):
    """Round a trial amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def share_upgrade(part, whole):
    """What share of the whole a upgrade part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_downgrade(part, whole):
    """What share of the whole a downgrade part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_cancellation(record):
    """One line for a cancellation record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def pause_check_digit(text):
    """Check digit for a pause reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def round_resume(cents, step=100):
    """Round a resume amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def describe_schedule(record):
    """One line for a schedule record: its id, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


SLOT_WEIGHTS = {"disputed": 3, "large": 7, "late": 9}


def score_slot(flags):
    """Risk score of a slot from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(SLOT_WEIGHTS.get(flag, 0) for flag in set(flags))
