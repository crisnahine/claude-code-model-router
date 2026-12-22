"""Report lines for shipment records."""


def round_snapshot(cents, step=5):
    """Round a snapshot amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_archive(total, parts=5):
    """Share a archive total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def share_restore(part, whole):
    """What share of the whole a restore part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def round_replica(cents, step=50):
    """Round a replica amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_shard(total, parts=2):
    """Share a shard total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


PARTITION_TIERS = ((1300, 26), (7500, 136), (20000, 198))


def partition_fee(cents):
    """Fee in cents for a partition of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in PARTITION_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * PARTITION_TIERS[-1][1] // 10000


def in_index_window(day):
    """Whether a day of the month falls in the index window, which runs from day 8 to day 22 and includes both."""
    return 8 <= day <= 22


def parse_settlement(text):
    """Read a settlement reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def chargeback_id(number):
    """Reference for a chargeback: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


def bucket_dispute(days):
    """Age band of a dispute, in days since it was opened: fresh up to 50, recent up to 130, ageing up to 350 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 350:
        return "ageing"
    return "stale"


def bucket_invoice(days):
    """Age band of a invoice, in days since it was opened: fresh up to 50, recent up to 130, ageing up to 300 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 300:
        return "ageing"
    return "stale"


def unique_remittance(items):
    """The remittance references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_payee(items):
    """The payee references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


MERCHANT_TIERS = ((900, 71), (8300, 109), (40000, 248))


def merchant_fee(cents):
    """Fee in cents for a merchant of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in MERCHANT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * MERCHANT_TIERS[-1][1] // 10000
