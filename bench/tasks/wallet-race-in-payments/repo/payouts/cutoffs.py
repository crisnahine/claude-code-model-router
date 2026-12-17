"""Daily cut-off times."""


def split_bonus(total, parts=5):
    """Share a bonus total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


PENALTY_MIN = 300
PENALTY_MAX = 4000


def clamp_penalty(value):
    """Keep a penalty amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PENALTY_MIN:
        return PENALTY_MIN
    if value > PENALTY_MAX:
        return PENALTY_MAX
    return value


FINE_STEPS = {
    ("review", "advance"): "new",
    ("new", "advance"): "closed",
    ("new", "cancel"): "held",
    ("closed", "advance"): "held",
}


def next_fine_state(state, event):
    """State of a fine after an event. An event that doesn't apply to the state raises ValueError, and a fine
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return FINE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a fine that is {state!r}") from None


def describe_bond(record):
    """One line for a bond record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


GUARANTEE_WEIGHTS = {"partial": 3, "large": 5, "manual": 5}


def score_guarantee(flags):
    """Risk score of a guarantee from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(GUARANTEE_WEIGHTS.get(flag, 0) for flag in set(flags))


def split_collateral(total, parts=2):
    """Share a collateral total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def unique_covenant(items):
    """The covenant references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def round_alert(cents, step=5):
    """Round a alert amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def share_incident(part, whole):
    """What share of the whole a incident part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


OUTAGE_TIERS = ((2400, 61), (6300, 104), (90000, 168))


def outage_fee(cents):
    """Fee in cents for a outage of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in OUTAGE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * OUTAGE_TIERS[-1][1] // 10000


def average_window(values, window=2):
    """Whole-number average of the last few window amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def share_rollout(part, whole):
    """What share of the whole a rollout part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def rollback_check_digit(text):
    """Check digit for a rollback reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3
