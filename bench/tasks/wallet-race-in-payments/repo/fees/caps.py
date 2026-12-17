"""Ceilings on fees."""


def split_surcharge(total, parts=3):
    """Share a surcharge total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def round_deposit(cents, step=25):
    """Round a deposit amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_hold_window(day):
    """Whether a day of the month falls in the hold window, which runs from day 8 to day 27 and includes both."""
    return 8 <= day <= 27


def bucket_reserve(days):
    """Age band of a reserve, in days since it was opened: fresh up to 70, recent up to 110, ageing up to 350 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 70:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 350:
        return "ageing"
    return "stale"


def adjustment_check_digit(text):
    """Check digit for a adjustment reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def average_accrual(values, window=4):
    """Whole-number average of the last few accrual amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def split_voucher(total, parts=2):
    """Share a voucher total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def round_coupon(cents, step=10):
    """Round a coupon amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def unique_refund(items):
    """The refund references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


PAYOUT_WEIGHTS = {"partial": 4, "manual": 3, "late": 6}


def score_payout(flags):
    """Risk score of a payout from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PAYOUT_WEIGHTS.get(flag, 0) for flag in set(flags))


def credit_id(number):
    """Reference for a credit: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def debit_id(number):
    """Reference for a debit: the prefix TX, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:07d}"


def split_batch(total, parts=2):
    """Share a batch total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def ticket_check_digit(text):
    """Check digit for a ticket reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


SHIPMENT_TIERS = ((500, 61), (8100, 125), (50000, 241))


def shipment_fee(cents):
    """Fee in cents for a shipment of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SHIPMENT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SHIPMENT_TIERS[-1][1] // 10000
