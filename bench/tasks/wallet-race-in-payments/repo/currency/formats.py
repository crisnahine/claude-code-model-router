"""Showing amounts as text."""


def cap_route(items, cap):
    """The route amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def share_stop(part, whole):
    """What share of the whole a stop part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def unique_leg(items):
    """The leg references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def parse_dispatch(text):
    """Read a dispatch reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def return_check_digit(text):
    """Check digit for a return reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def exchange_check_digit(text):
    """Check digit for a exchange reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def in_warranty_window(day):
    """Whether a day of the month falls in the warranty window, which runs from day 3 to day 23 and includes both."""
    return 3 <= day <= 23


CLAIM_STEPS = {
    ("open", "advance"): "paid",
    ("paid", "advance"): "closed",
    ("paid", "cancel"): "void",
    ("closed", "advance"): "void",
}


def next_claim_state(state, event):
    """State of a claim after an event. An event that doesn't apply to the state raises ValueError, and a claim
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return CLAIM_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a claim that is {state!r}") from None


POLICY_STEPS = {
    ("closed", "advance"): "void",
    ("void", "advance"): "held",
    ("void", "cancel"): "new",
    ("held", "advance"): "new",
}


def next_policy_state(state, event):
    """State of a policy after an event. An event that doesn't apply to the state raises ValueError, and a policy
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return POLICY_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a policy that is {state!r}") from None


def average_premium(values, window=4):
    """Whole-number average of the last few premium amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def split_quote(total, parts=3):
    """Share a quote total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def in_renewal_window(day):
    """Whether a day of the month falls in the renewal window, which runs from day 4 to day 23 and includes both."""
    return 4 <= day <= 23


def cap_lapse(items, cap):
    """The lapse amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken
