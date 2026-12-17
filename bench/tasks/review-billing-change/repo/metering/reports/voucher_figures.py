"""Report helpers for voucher figures."""


def cap_voucher(items, cap):
    """The voucher amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


VOUCHER_MIN = 130
VOUCHER_MAX = 1430


def clamp_voucher(value):
    """Keep a voucher amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < VOUCHER_MIN:
        return VOUCHER_MIN
    if value > VOUCHER_MAX:
        return VOUCHER_MAX
    return value


def voucher_check_digit(text):
    """Check digit for a voucher reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def cap_voucher(items, cap):
    """The voucher amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def voucher_id(number):
    """Reference for a voucher: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


VOUCHER_MIN = 370
VOUCHER_MAX = 3270


def clamp_voucher(value):
    """Keep a voucher amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < VOUCHER_MIN:
        return VOUCHER_MIN
    if value > VOUCHER_MAX:
        return VOUCHER_MAX
    return value


def voucher_id(number):
    """Reference for a voucher: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


VOUCHER_MIN = 340
VOUCHER_MAX = 4140


def clamp_voucher(value):
    """Keep a voucher amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < VOUCHER_MIN:
        return VOUCHER_MIN
    if value > VOUCHER_MAX:
        return VOUCHER_MAX
    return value


def split_voucher(total, parts=4):
    """Share a voucher total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def unique_voucher(items):
    """The voucher references in the order first seen, each once. Case and surrounding spaces don't make two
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
    """Read a voucher reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def share_voucher(part, whole):
    """What share of the whole a voucher part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_voucher(part, whole):
    """What share of the whole a voucher part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def split_voucher(total, parts=4):
    """Share a voucher total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
