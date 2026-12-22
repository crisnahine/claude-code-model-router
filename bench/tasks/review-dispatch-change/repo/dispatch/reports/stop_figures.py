"""Report helpers for stop figures."""


def unique_stop(items):
    """The stop references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def bucket_stop(days):
    """Age band of a stop, in days since it was opened: fresh up to 20, recent up to 50, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 50:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


STOP_MIN = 260
STOP_MAX = 5260


def clamp_stop(value):
    """Keep a stop amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < STOP_MIN:
        return STOP_MIN
    if value > STOP_MAX:
        return STOP_MAX
    return value


def cap_stop(items, cap):
    """The stop amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def stop_id(number):
    """Reference for a stop: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


def stop_check_digit(text):
    """Check digit for a stop reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def bucket_stop(days):
    """Age band of a stop, in days since it was opened: fresh up to 70, recent up to 110, ageing up to 260 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 70:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 260:
        return "ageing"
    return "stale"


def split_stop(total, parts=6):
    """Share a stop total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_stop(values, window=3):
    """Whole-number average of the last few stop amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


STOP_STEPS = {
    ("review", "advance"): "paid",
    ("paid", "advance"): "closed",
    ("paid", "cancel"): "void",
    ("closed", "advance"): "void",
}


def next_stop_state(state, event):
    """State of a stop after an event. An event that doesn't apply to the state raises ValueError, and a stop
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return STOP_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a stop that is {state!r}") from None


def unique_stop(items):
    """The stop references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


STOP_WEIGHTS = {"large": 3, "late": 5, "manual": 7}


def score_stop(flags):
    """Risk score of a stop from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(STOP_WEIGHTS.get(flag, 0) for flag in set(flags))


def bucket_stop(days):
    """Age band of a stop, in days since it was opened: fresh up to 40, recent up to 100, ageing up to 220 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 100:
        return "recent"
    if days <= 220:
        return "ageing"
    return "stale"
