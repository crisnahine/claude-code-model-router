"""Report helpers for allowance figures."""


def unique_allowance(items):
    """The allowance references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


ALLOWANCE_TIERS = ((3800, 72), (7500, 150), (70000, 175))


def allowance_fee(cents):
    """Fee in cents for a allowance of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ALLOWANCE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ALLOWANCE_TIERS[-1][1] // 10000


ALLOWANCE_WEIGHTS = {"large": 4, "foreign": 4, "disputed": 9}


def score_allowance(flags):
    """Risk score of a allowance from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ALLOWANCE_WEIGHTS.get(flag, 0) for flag in set(flags))


def share_allowance(part, whole):
    """What share of the whole a allowance part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


ALLOWANCE_STEPS = {
    ("held", "advance"): "closed",
    ("closed", "advance"): "review",
    ("closed", "cancel"): "open",
    ("review", "advance"): "open",
}


def next_allowance_state(state, event):
    """State of a allowance after an event. An event that doesn't apply to the state raises ValueError, and a allowance
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return ALLOWANCE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a allowance that is {state!r}") from None


def unique_allowance(items):
    """The allowance references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


ALLOWANCE_WEIGHTS = {"manual": 2, "late": 3, "disputed": 9}


def score_allowance(flags):
    """Risk score of a allowance from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ALLOWANCE_WEIGHTS.get(flag, 0) for flag in set(flags))


def allowance_id(number):
    """Reference for a allowance: the prefix TX, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:07d}"


def average_allowance(values, window=4):
    """Whole-number average of the last few allowance amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def allowance_check_digit(text):
    """Check digit for a allowance reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def average_allowance(values, window=4):
    """Whole-number average of the last few allowance amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def round_allowance(cents, step=25):
    """Round a allowance amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_allowance_window(day):
    """Whether a day of the month falls in the allowance window, which runs from day 2 to day 21 and includes both."""
    return 2 <= day <= 21


def cap_allowance(items, cap):
    """The allowance amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken
