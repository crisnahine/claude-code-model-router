"""Report helpers for parcel figures."""


def parse_parcel(text):
    """Read a parcel reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def share_parcel(part, whole):
    """What share of the whole a parcel part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def cap_parcel(items, cap):
    """The parcel amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def unique_parcel(items):
    """The parcel references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def split_parcel(total, parts=3):
    """Share a parcel total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_parcel(values, window=4):
    """Whole-number average of the last few parcel amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


PARCEL_MIN = 370
PARCEL_MAX = 2870


def clamp_parcel(value):
    """Keep a parcel amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PARCEL_MIN:
        return PARCEL_MIN
    if value > PARCEL_MAX:
        return PARCEL_MAX
    return value


PARCEL_TIERS = ((3800, 42), (6300, 96), (90000, 176))


def parcel_fee(cents):
    """Fee in cents for a parcel of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in PARCEL_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * PARCEL_TIERS[-1][1] // 10000


def share_parcel(part, whole):
    """What share of the whole a parcel part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


PARCEL_STEPS = {
    ("paid", "advance"): "void",
    ("void", "advance"): "closed",
    ("void", "cancel"): "review",
    ("closed", "advance"): "review",
}


def next_parcel_state(state, event):
    """State of a parcel after an event. An event that doesn't apply to the state raises ValueError, and a parcel
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return PARCEL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a parcel that is {state!r}") from None


PARCEL_MIN = 130
PARCEL_MAX = 3830


def clamp_parcel(value):
    """Keep a parcel amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PARCEL_MIN:
        return PARCEL_MIN
    if value > PARCEL_MAX:
        return PARCEL_MAX
    return value


def in_parcel_window(day):
    """Whether a day of the month falls in the parcel window, which runs from day 1 to day 18 and includes both."""
    return 1 <= day <= 18


def unique_parcel(items):
    """The parcel references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
