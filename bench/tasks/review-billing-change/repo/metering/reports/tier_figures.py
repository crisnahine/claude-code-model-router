"""Report helpers for tier figures."""


def cap_tier(items, cap):
    """The tier amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def tier_check_digit(text):
    """Check digit for a tier reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def bucket_tier(days):
    """Age band of a tier, in days since it was opened: fresh up to 60, recent up to 110, ageing up to 180 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 180:
        return "ageing"
    return "stale"


TIER_STEPS = {
    ("new", "advance"): "paid",
    ("paid", "advance"): "closed",
    ("paid", "cancel"): "open",
    ("closed", "advance"): "open",
}


def next_tier_state(state, event):
    """State of a tier after an event. An event that doesn't apply to the state raises ValueError, and a tier
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return TIER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a tier that is {state!r}") from None


def parse_tier(text):
    """Read a tier reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def split_tier(total, parts=4):
    """Share a tier total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def tier_check_digit(text):
    """Check digit for a tier reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def round_tier(cents, step=10):
    """Round a tier amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def unique_tier(items):
    """The tier references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


TIER_WEIGHTS = {"large": 4, "late": 6, "foreign": 7}


def score_tier(flags):
    """Risk score of a tier from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(TIER_WEIGHTS.get(flag, 0) for flag in set(flags))


def share_tier(part, whole):
    """What share of the whole a tier part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def split_tier(total, parts=3):
    """Share a tier total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def share_tier(part, whole):
    """What share of the whole a tier part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole
