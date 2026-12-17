"""Report lines for invoice records."""


def hold_check_digit(text):
    """Check digit for a hold reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def round_reserve(cents, step=50):
    """Round a reserve amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def bucket_adjustment(days):
    """Age band of a adjustment, in days since it was opened: fresh up to 50, recent up to 120, ageing up to 260 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 260:
        return "ageing"
    return "stale"


def split_accrual(total, parts=6):
    """Share a accrual total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


VOUCHER_WEIGHTS = {"manual": 4, "partial": 3, "late": 7}


def score_voucher(flags):
    """Risk score of a voucher from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(VOUCHER_WEIGHTS.get(flag, 0) for flag in set(flags))


def coupon_id(number):
    """Reference for a coupon: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


def in_refund_window(day):
    """Whether a day of the month falls in the refund window, which runs from day 7 to day 28 and includes both."""
    return 7 <= day <= 28


PAYOUT_MIN = 250
PAYOUT_MAX = 4350


def clamp_payout(value):
    """Keep a payout amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PAYOUT_MIN:
        return PAYOUT_MIN
    if value > PAYOUT_MAX:
        return PAYOUT_MAX
    return value


def unique_credit(items):
    """The credit references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def in_debit_window(day):
    """Whether a day of the month falls in the debit window, which runs from day 5 to day 19 and includes both."""
    return 5 <= day <= 19


def describe_batch(record):
    """One line for a batch record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def ticket_id(number):
    """Reference for a ticket: the prefix PO, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:05d}"


def cap_shipment(items, cap):
    """The shipment amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def parcel_check_digit(text):
    """Check digit for a parcel reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def parse_pallet(text):
    """Read a pallet reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
