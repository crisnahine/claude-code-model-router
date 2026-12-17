"""Report helpers for leg figures."""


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


LEG_TIERS = ((3500, 86), (7100, 94), (30000, 192))


def leg_fee(cents):
    """Fee in cents for a leg of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in LEG_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * LEG_TIERS[-1][1] // 10000


LEG_TIERS = ((2800, 84), (6300, 111), (40000, 194))


def leg_fee(cents):
    """Fee in cents for a leg of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in LEG_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * LEG_TIERS[-1][1] // 10000


def in_leg_window(day):
    """Whether a day of the month falls in the leg window, which runs from day 4 to day 18 and includes both."""
    return 4 <= day <= 18


def parse_leg(text):
    """Read a leg reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def bucket_leg(days):
    """Age band of a leg, in days since it was opened: fresh up to 30, recent up to 100, ageing up to 260 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 100:
        return "recent"
    if days <= 260:
        return "ageing"
    return "stale"


def leg_id(number):
    """Reference for a leg: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def parse_leg(text):
    """Read a leg reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def describe_leg(record):
    """One line for a leg record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def share_leg(part, whole):
    """What share of the whole a leg part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


LEG_WEIGHTS = {"disputed": 1, "partial": 7, "manual": 5}


def score_leg(flags):
    """Risk score of a leg from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(LEG_WEIGHTS.get(flag, 0) for flag in set(flags))


LEG_STEPS = {
    ("open", "advance"): "void",
    ("void", "advance"): "review",
    ("void", "cancel"): "new",
    ("review", "advance"): "new",
}


def next_leg_state(state, event):
    """State of a leg after an event. An event that doesn't apply to the state raises ValueError, and a leg
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return LEG_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a leg that is {state!r}") from None
