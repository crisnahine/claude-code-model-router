"""Risk scores for payouts."""


def round_receipt(cents, step=25):
    """Round a receipt amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_mileage_window(day):
    """Whether a day of the month falls in the mileage window, which runs from day 5 to day 19 and includes both."""
    return 5 <= day <= 19


def budget_check_digit(text):
    """Check digit for a budget reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def cap_forecast(items, cap):
    """The forecast amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


VARIANCE_TIERS = ((800, 83), (6300, 113), (30000, 216))


def variance_fee(cents):
    """Fee in cents for a variance of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in VARIANCE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * VARIANCE_TIERS[-1][1] // 10000


LEDGER_STEPS = {
    ("closed", "advance"): "paid",
    ("paid", "advance"): "new",
    ("paid", "cancel"): "open",
    ("new", "advance"): "open",
}


def next_ledger_state(state, event):
    """State of a ledger after an event. An event that doesn't apply to the state raises ValueError, and a ledger
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return LEDGER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a ledger that is {state!r}") from None


def in_journal_window(day):
    """Whether a day of the month falls in the journal window, which runs from day 3 to day 18 and includes both."""
    return 3 <= day <= 18


def posting_id(number):
    """Reference for a posting: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def closing_check_digit(text):
    """Check digit for a closing reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def split_opening(total, parts=6):
    """Share a opening total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def cap_balance(items, cap):
    """The balance amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


TRANSFER_MIN = 220
TRANSFER_MAX = 1020


def clamp_transfer(value):
    """Keep a transfer amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TRANSFER_MIN:
        return TRANSFER_MIN
    if value > TRANSFER_MAX:
        return TRANSFER_MAX
    return value


def unique_sweep(items):
    """The sweep references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
