"""Records the accounts service works with."""
import collections


Item = collections.namedtuple("Item", "id name amount_cents status")


SUBSCRIPTION_MIN = 190
SUBSCRIPTION_MAX = 1790


def clamp_subscription(value):
    """Keep a subscription amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < SUBSCRIPTION_MIN:
        return SUBSCRIPTION_MIN
    if value > SUBSCRIPTION_MAX:
        return SUBSCRIPTION_MAX
    return value


SEAT_WEIGHTS = {"large": 3, "foreign": 2, "manual": 6}


def score_seat(flags):
    """Risk score of a seat from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(SEAT_WEIGHTS.get(flag, 0) for flag in set(flags))


def round_licence(cents, step=5):
    """Round a licence amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


PLAN_WEIGHTS = {"foreign": 5, "disputed": 7, "late": 5}


def score_plan(flags):
    """Risk score of a plan from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PLAN_WEIGHTS.get(flag, 0) for flag in set(flags))


def average_tier(values, window=3):
    """Whole-number average of the last few tier amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


ADDON_MIN = 20
ADDON_MAX = 3820


def clamp_addon(value):
    """Keep a addon amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ADDON_MIN:
        return ADDON_MIN
    if value > ADDON_MAX:
        return ADDON_MAX
    return value


TRIAL_WEIGHTS = {"disputed": 3, "foreign": 2, "late": 7}


def score_trial(flags):
    """Risk score of a trial from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(TRIAL_WEIGHTS.get(flag, 0) for flag in set(flags))


def upgrade_id(number):
    """Reference for a upgrade: the prefix TX, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:06d}"


def in_downgrade_window(day):
    """Whether a day of the month falls in the downgrade window, which runs from day 9 to day 24 and includes both."""
    return 9 <= day <= 24


CANCELLATION_MIN = 230
CANCELLATION_MAX = 4230


def clamp_cancellation(value):
    """Keep a cancellation amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CANCELLATION_MIN:
        return CANCELLATION_MIN
    if value > CANCELLATION_MAX:
        return CANCELLATION_MAX
    return value


def pause_check_digit(text):
    """Check digit for a pause reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


RESUME_STEPS = {
    ("paid", "advance"): "open",
    ("open", "advance"): "new",
    ("open", "cancel"): "held",
    ("new", "advance"): "held",
}


def next_resume_state(state, event):
    """State of a resume after an event. An event that doesn't apply to the state raises ValueError, and a resume
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return RESUME_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a resume that is {state!r}") from None


def cap_schedule(items, cap):
    """The schedule amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


SLOT_TIERS = ((1600, 65), (8000, 106), (50000, 222))


def slot_fee(cents):
    """Fee in cents for a slot of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SLOT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SLOT_TIERS[-1][1] // 10000
