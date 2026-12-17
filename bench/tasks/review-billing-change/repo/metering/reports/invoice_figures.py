"""Report helpers for invoice figures."""


INVOICE_STEPS = {
    ("open", "advance"): "review",
    ("review", "advance"): "closed",
    ("review", "cancel"): "held",
    ("closed", "advance"): "held",
}


def next_invoice_state(state, event):
    """State of a invoice after an event. An event that doesn't apply to the state raises ValueError, and a invoice
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return INVOICE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a invoice that is {state!r}") from None


def parse_invoice(text):
    """Read a invoice reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def cap_invoice(items, cap):
    """The invoice amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def round_invoice(cents, step=25):
    """Round a invoice amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


INVOICE_MIN = 130
INVOICE_MAX = 1330


def clamp_invoice(value):
    """Keep a invoice amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < INVOICE_MIN:
        return INVOICE_MIN
    if value > INVOICE_MAX:
        return INVOICE_MAX
    return value


INVOICE_TIERS = ((3800, 36), (7900, 153), (70000, 193))


def invoice_fee(cents):
    """Fee in cents for a invoice of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in INVOICE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * INVOICE_TIERS[-1][1] // 10000


def in_invoice_window(day):
    """Whether a day of the month falls in the invoice window, which runs from day 1 to day 20 and includes both."""
    return 1 <= day <= 20


def parse_invoice(text):
    """Read a invoice reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def invoice_id(number):
    """Reference for a invoice: the prefix RC, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:06d}"


def parse_invoice(text):
    """Read a invoice reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def invoice_check_digit(text):
    """Check digit for a invoice reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def parse_invoice(text):
    """Read a invoice reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
