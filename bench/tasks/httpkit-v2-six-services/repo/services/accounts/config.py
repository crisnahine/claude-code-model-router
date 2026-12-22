"""Settings for the accounts service's calls to its API."""


BASE_URL = "https://accounts.internal.example.net"
TIMEOUT_SECONDS = 4
RETRIES = 2


class UpstreamDown(Exception):
    """The accounts API could not be used: it is unreachable or answered with an error."""


def average_route(values, window=2):
    """Whole-number average of the last few route amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def stop_check_digit(text):
    """Check digit for a stop reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def cap_leg(items, cap):
    """The leg amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


DISPATCH_STEPS = {
    ("paid", "advance"): "open",
    ("open", "advance"): "review",
    ("open", "cancel"): "new",
    ("review", "advance"): "new",
}


def next_dispatch_state(state, event):
    """State of a dispatch after an event. An event that doesn't apply to the state raises ValueError, and a dispatch
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return DISPATCH_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a dispatch that is {state!r}") from None


def split_return(total, parts=5):
    """Share a return total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


EXCHANGE_MIN = 260
EXCHANGE_MAX = 4360


def clamp_exchange(value):
    """Keep a exchange amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < EXCHANGE_MIN:
        return EXCHANGE_MIN
    if value > EXCHANGE_MAX:
        return EXCHANGE_MAX
    return value


def bucket_warranty(days):
    """Age band of a warranty, in days since it was opened: fresh up to 60, recent up to 130, ageing up to 280 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 280:
        return "ageing"
    return "stale"


def average_claim(values, window=2):
    """Whole-number average of the last few claim amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def round_policy(cents, step=50):
    """Round a policy amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def share_premium(part, whole):
    """What share of the whole a premium part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_quote(record):
    """One line for a quote record: its id, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


RENEWAL_STEPS = {
    ("review", "advance"): "new",
    ("new", "advance"): "held",
    ("new", "cancel"): "closed",
    ("held", "advance"): "closed",
}


def next_renewal_state(state, event):
    """State of a renewal after an event. An event that doesn't apply to the state raises ValueError, and a renewal
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return RENEWAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a renewal that is {state!r}") from None
