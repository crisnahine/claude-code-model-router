"""Settings for the notify service's calls to its API."""


BASE_URL = "https://notify.internal.example.net"


class UpstreamDown(Exception):
    """The notify API could not be used: it is unreachable or answered with an error."""


def unique_commission(items):
    """The commission references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


BONUS_MIN = 200
BONUS_MAX = 3700


def clamp_bonus(value):
    """Keep a bonus amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BONUS_MIN:
        return BONUS_MIN
    if value > BONUS_MAX:
        return BONUS_MAX
    return value


PENALTY_MIN = 160
PENALTY_MAX = 1460


def clamp_penalty(value):
    """Keep a penalty amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PENALTY_MIN:
        return PENALTY_MIN
    if value > PENALTY_MAX:
        return PENALTY_MAX
    return value


def round_fine(cents, step=10):
    """Round a fine amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


BOND_STEPS = {
    ("new", "advance"): "review",
    ("review", "advance"): "paid",
    ("review", "cancel"): "closed",
    ("paid", "advance"): "closed",
}


def next_bond_state(state, event):
    """State of a bond after an event. An event that doesn't apply to the state raises ValueError, and a bond
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return BOND_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a bond that is {state!r}") from None


def average_guarantee(values, window=3):
    """Whole-number average of the last few guarantee amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_collateral_window(day):
    """Whether a day of the month falls in the collateral window, which runs from day 7 to day 18 and includes both."""
    return 7 <= day <= 18


def round_covenant(cents, step=10):
    """Round a covenant amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def round_alert(cents, step=10):
    """Round a alert amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


INCIDENT_STEPS = {
    ("paid", "advance"): "review",
    ("review", "advance"): "open",
    ("review", "cancel"): "void",
    ("open", "advance"): "void",
}


def next_incident_state(state, event):
    """State of a incident after an event. An event that doesn't apply to the state raises ValueError, and a incident
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return INCIDENT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a incident that is {state!r}") from None


def parse_outage(text):
    """Read a outage reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def split_window(total, parts=2):
    """Share a window total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def in_rollout_window(day):
    """Whether a day of the month falls in the rollout window, which runs from day 9 to day 24 and includes both."""
    return 9 <= day <= 24
