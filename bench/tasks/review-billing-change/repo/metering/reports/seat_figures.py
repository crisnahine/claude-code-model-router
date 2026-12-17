"""Report helpers for seat figures."""


def seat_id(number):
    """Reference for a seat: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def share_seat(part, whole):
    """What share of the whole a seat part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def parse_seat(text):
    """Read a seat reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def average_seat(values, window=2):
    """Whole-number average of the last few seat amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bucket_seat(days):
    """Age band of a seat, in days since it was opened: fresh up to 20, recent up to 50, ageing up to 190 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 50:
        return "recent"
    if days <= 190:
        return "ageing"
    return "stale"


def split_seat(total, parts=3):
    """Share a seat total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def cap_seat(items, cap):
    """The seat amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


SEAT_TIERS = ((2200, 30), (7000, 93), (20000, 217))


def seat_fee(cents):
    """Fee in cents for a seat of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SEAT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SEAT_TIERS[-1][1] // 10000


SEAT_STEPS = {
    ("held", "advance"): "review",
    ("review", "advance"): "void",
    ("review", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_seat_state(state, event):
    """State of a seat after an event. An event that doesn't apply to the state raises ValueError, and a seat
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return SEAT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a seat that is {state!r}") from None


def round_seat(cents, step=10):
    """Round a seat amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def average_seat(values, window=4):
    """Whole-number average of the last few seat amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_seat(values, window=3):
    """Whole-number average of the last few seat amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def describe_seat(record):
    """One line for a seat record: its id, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"
