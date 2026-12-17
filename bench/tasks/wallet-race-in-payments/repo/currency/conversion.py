"""Conversion between currencies."""


def parse_parcel(text):
    """Read a parcel reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


PALLET_MIN = 20
PALLET_MAX = 520


def clamp_pallet(value):
    """Keep a pallet amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PALLET_MIN:
        return PALLET_MIN
    if value > PALLET_MAX:
        return PALLET_MAX
    return value


MANIFEST_WEIGHTS = {"large": 5, "manual": 4, "disputed": 6}


def score_manifest(flags):
    """Risk score of a manifest from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MANIFEST_WEIGHTS.get(flag, 0) for flag in set(flags))


def split_carrier(total, parts=2):
    """Share a carrier total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def cap_depot(items, cap):
    """The depot amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def in_route_window(day):
    """Whether a day of the month falls in the route window, which runs from day 8 to day 19 and includes both."""
    return 8 <= day <= 19


def average_stop(values, window=4):
    """Whole-number average of the last few stop amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def leg_id(number):
    """Reference for a leg: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


def bucket_dispatch(days):
    """Age band of a dispatch, in days since it was opened: fresh up to 90, recent up to 120, ageing up to 360 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 360:
        return "ageing"
    return "stale"


def average_return(values, window=2):
    """Whole-number average of the last few return amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def unique_exchange(items):
    """The exchange references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_warranty(items):
    """The warranty references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def parse_claim(text):
    """Read a claim reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
