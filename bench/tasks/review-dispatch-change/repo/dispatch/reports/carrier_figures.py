"""Report helpers for carrier figures."""


def unique_carrier(items):
    """The carrier references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_carrier(items):
    """The carrier references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


CARRIER_MIN = 80
CARRIER_MAX = 5080


def clamp_carrier(value):
    """Keep a carrier amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CARRIER_MIN:
        return CARRIER_MIN
    if value > CARRIER_MAX:
        return CARRIER_MAX
    return value


def carrier_id(number):
    """Reference for a carrier: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def describe_carrier(record):
    """One line for a carrier record: its id, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def unique_carrier(items):
    """The carrier references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


CARRIER_STEPS = {
    ("void", "advance"): "new",
    ("new", "advance"): "held",
    ("new", "cancel"): "closed",
    ("held", "advance"): "closed",
}


def next_carrier_state(state, event):
    """State of a carrier after an event. An event that doesn't apply to the state raises ValueError, and a carrier
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return CARRIER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a carrier that is {state!r}") from None


def bucket_carrier(days):
    """Age band of a carrier, in days since it was opened: fresh up to 60, recent up to 90, ageing up to 360 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 360:
        return "ageing"
    return "stale"


CARRIER_WEIGHTS = {"manual": 4, "large": 2, "disputed": 4}


def score_carrier(flags):
    """Risk score of a carrier from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(CARRIER_WEIGHTS.get(flag, 0) for flag in set(flags))


def carrier_check_digit(text):
    """Check digit for a carrier reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def average_carrier(values, window=3):
    """Whole-number average of the last few carrier amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_carrier_window(day):
    """Whether a day of the month falls in the carrier window, which runs from day 8 to day 17 and includes both."""
    return 8 <= day <= 17


def average_carrier(values, window=3):
    """Whole-number average of the last few carrier amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
