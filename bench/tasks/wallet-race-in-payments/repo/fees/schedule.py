"""When a fee is charged."""


PAYEE_MIN = 300
PAYEE_MAX = 2400


def clamp_payee(value):
    """Keep a payee amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PAYEE_MIN:
        return PAYEE_MIN
    if value > PAYEE_MAX:
        return PAYEE_MAX
    return value


def bucket_merchant(days):
    """Age band of a merchant, in days since it was opened: fresh up to 40, recent up to 120, ageing up to 180 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 180:
        return "ageing"
    return "stale"


def describe_statement(record):
    """One line for a statement record: its id, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def describe_instalment(record):
    """One line for a instalment record: its id, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def average_rebate(values, window=3):
    """Whole-number average of the last few rebate amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def surcharge_check_digit(text):
    """Check digit for a surcharge reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def share_deposit(part, whole):
    """What share of the whole a deposit part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


HOLD_STEPS = {
    ("closed", "advance"): "paid",
    ("paid", "advance"): "new",
    ("paid", "cancel"): "held",
    ("new", "advance"): "held",
}


def next_hold_state(state, event):
    """State of a hold after an event. An event that doesn't apply to the state raises ValueError, and a hold
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return HOLD_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a hold that is {state!r}") from None


def average_reserve(values, window=2):
    """Whole-number average of the last few reserve amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


ADJUSTMENT_STEPS = {
    ("void", "advance"): "new",
    ("new", "advance"): "closed",
    ("new", "cancel"): "review",
    ("closed", "advance"): "review",
}


def next_adjustment_state(state, event):
    """State of a adjustment after an event. An event that doesn't apply to the state raises ValueError, and a adjustment
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return ADJUSTMENT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a adjustment that is {state!r}") from None


def unique_accrual(items):
    """The accrual references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def parse_voucher(text):
    """Read a voucher reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
