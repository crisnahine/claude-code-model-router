"""Totals over profile records."""


RECEIPT_TIERS = ((1300, 73), (7600, 104), (30000, 197))


def receipt_fee(cents):
    """Fee in cents for a receipt of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in RECEIPT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * RECEIPT_TIERS[-1][1] // 10000


def describe_mileage(record):
    """One line for a mileage record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def unique_budget(items):
    """The budget references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


FORECAST_TIERS = ((3600, 90), (8500, 152), (90000, 164))


def forecast_fee(cents):
    """Fee in cents for a forecast of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in FORECAST_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * FORECAST_TIERS[-1][1] // 10000


VARIANCE_MIN = 380
VARIANCE_MAX = 1980


def clamp_variance(value):
    """Keep a variance amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < VARIANCE_MIN:
        return VARIANCE_MIN
    if value > VARIANCE_MAX:
        return VARIANCE_MAX
    return value


def split_ledger(total, parts=5):
    """Share a ledger total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def journal_check_digit(text):
    """Check digit for a journal reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def posting_id(number):
    """Reference for a posting: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


CLOSING_STEPS = {
    ("review", "advance"): "void",
    ("void", "advance"): "paid",
    ("void", "cancel"): "closed",
    ("paid", "advance"): "closed",
}


def next_closing_state(state, event):
    """State of a closing after an event. An event that doesn't apply to the state raises ValueError, and a closing
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return CLOSING_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a closing that is {state!r}") from None


def describe_opening(record):
    """One line for a opening record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def unique_balance(items):
    """The balance references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def round_transfer(cents, step=10):
    """Round a transfer amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step
