"""Report helpers for mileage figures."""


def unique_mileage(items):
    """The mileage references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_mileage(items):
    """The mileage references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def share_mileage(part, whole):
    """What share of the whole a mileage part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_mileage(record):
    """One line for a mileage record: its id, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


MILEAGE_TIERS = ((3600, 90), (6600, 130), (60000, 233))


def mileage_fee(cents):
    """Fee in cents for a mileage of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in MILEAGE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * MILEAGE_TIERS[-1][1] // 10000


def mileage_id(number):
    """Reference for a mileage: the prefix RC, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:06d}"


def share_mileage(part, whole):
    """What share of the whole a mileage part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def split_mileage(total, parts=5):
    """Share a mileage total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def share_mileage(part, whole):
    """What share of the whole a mileage part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


MILEAGE_TIERS = ((3000, 25), (6100, 137), (90000, 252))


def mileage_fee(cents):
    """Fee in cents for a mileage of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in MILEAGE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * MILEAGE_TIERS[-1][1] // 10000


def mileage_id(number):
    """Reference for a mileage: the prefix PO, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:06d}"


def mileage_check_digit(text):
    """Check digit for a mileage reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def split_mileage(total, parts=3):
    """Share a mileage total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def split_mileage(total, parts=6):
    """Share a mileage total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
