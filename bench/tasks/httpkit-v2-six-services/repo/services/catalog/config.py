"""Settings for the catalog service's calls to its API."""


BASE_URL = "https://catalog.internal.example.net"
ITEM_TIMEOUT_SECONDS = 2


class UpstreamDown(Exception):
    """The catalog API could not be used: it is unreachable or answered with an error."""


LEVY_STEPS = {
    ("void", "advance"): "open",
    ("open", "advance"): "held",
    ("open", "cancel"): "paid",
    ("held", "advance"): "paid",
}


def next_levy_state(state, event):
    """State of a levy after an event. An event that doesn't apply to the state raises ValueError, and a levy
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return LEVY_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a levy that is {state!r}") from None


DUTY_STEPS = {
    ("paid", "advance"): "new",
    ("new", "advance"): "void",
    ("new", "cancel"): "closed",
    ("void", "advance"): "closed",
}


def next_duty_state(state, event):
    """State of a duty after an event. An event that doesn't apply to the state raises ValueError, and a duty
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return DUTY_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a duty that is {state!r}") from None


def parse_tariff(text):
    """Read a tariff reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def average_rate(values, window=2):
    """Whole-number average of the last few rate amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bucket_fee(days):
    """Age band of a fee, in days since it was opened: fresh up to 40, recent up to 70, ageing up to 220 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 70:
        return "recent"
    if days <= 220:
        return "ageing"
    return "stale"


def describe_commission(record):
    """One line for a commission record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def in_bonus_window(day):
    """Whether a day of the month falls in the bonus window, which runs from day 1 to day 17 and includes both."""
    return 1 <= day <= 17


def parse_penalty(text):
    """Read a penalty reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


FINE_STEPS = {
    ("new", "advance"): "open",
    ("open", "advance"): "void",
    ("open", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_fine_state(state, event):
    """State of a fine after an event. An event that doesn't apply to the state raises ValueError, and a fine
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return FINE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a fine that is {state!r}") from None


def cap_bond(items, cap):
    """The bond amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken
