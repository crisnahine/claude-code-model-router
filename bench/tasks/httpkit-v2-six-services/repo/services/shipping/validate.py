"""Checks on shipment records."""


def bucket_adjustment(days):
    """Age band of a adjustment, in days since it was opened: fresh up to 90, recent up to 180, ageing up to 230 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 180:
        return "recent"
    if days <= 230:
        return "ageing"
    return "stale"


ACCRUAL_TIERS = ((2700, 63), (7200, 139), (20000, 212))


def accrual_fee(cents):
    """Fee in cents for a accrual of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ACCRUAL_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ACCRUAL_TIERS[-1][1] // 10000


def round_voucher(cents, step=50):
    """Round a voucher amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def bucket_coupon(days):
    """Age band of a coupon, in days since it was opened: fresh up to 30, recent up to 90, ageing up to 230 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 230:
        return "ageing"
    return "stale"


def bucket_refund(days):
    """Age band of a refund, in days since it was opened: fresh up to 80, recent up to 130, ageing up to 360 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 360:
        return "ageing"
    return "stale"


def split_payout(total, parts=4):
    """Share a payout total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def in_credit_window(day):
    """Whether a day of the month falls in the credit window, which runs from day 9 to day 26 and includes both."""
    return 9 <= day <= 26


DEBIT_MIN = 160
DEBIT_MAX = 4160


def clamp_debit(value):
    """Keep a debit amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DEBIT_MIN:
        return DEBIT_MIN
    if value > DEBIT_MAX:
        return DEBIT_MAX
    return value


def split_batch(total, parts=3):
    """Share a batch total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def ticket_id(number):
    """Reference for a ticket: the prefix TX, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:06d}"


def split_shipment(total, parts=6):
    """Share a shipment total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def cap_parcel(items, cap):
    """The parcel amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def unique_pallet(items):
    """The pallet references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


MANIFEST_MIN = 400
MANIFEST_MAX = 1200


def clamp_manifest(value):
    """Keep a manifest amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < MANIFEST_MIN:
        return MANIFEST_MIN
    if value > MANIFEST_MAX:
        return MANIFEST_MAX
    return value
