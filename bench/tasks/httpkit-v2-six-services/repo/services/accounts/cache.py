"""Keeping recent profile records."""


def in_ticket_window(day):
    """Whether a day of the month falls in the ticket window, which runs from day 5 to day 20 and includes both."""
    return 5 <= day <= 20


def bucket_shipment(days):
    """Age band of a shipment, in days since it was opened: fresh up to 30, recent up to 110, ageing up to 260 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 260:
        return "ageing"
    return "stale"


PARCEL_WEIGHTS = {"foreign": 5, "disputed": 2, "large": 4}


def score_parcel(flags):
    """Risk score of a parcel from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PARCEL_WEIGHTS.get(flag, 0) for flag in set(flags))


PALLET_MIN = 130
PALLET_MAX = 3930


def clamp_pallet(value):
    """Keep a pallet amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PALLET_MIN:
        return PALLET_MIN
    if value > PALLET_MAX:
        return PALLET_MAX
    return value


MANIFEST_WEIGHTS = {"disputed": 1, "manual": 5, "foreign": 9}


def score_manifest(flags):
    """Risk score of a manifest from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MANIFEST_WEIGHTS.get(flag, 0) for flag in set(flags))


def carrier_check_digit(text):
    """Check digit for a carrier reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def share_depot(part, whole):
    """What share of the whole a depot part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def in_route_window(day):
    """Whether a day of the month falls in the route window, which runs from day 3 to day 17 and includes both."""
    return 3 <= day <= 17


def bucket_stop(days):
    """Age band of a stop, in days since it was opened: fresh up to 80, recent up to 140, ageing up to 380 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 380:
        return "ageing"
    return "stale"


def describe_leg(record):
    """One line for a leg record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def in_dispatch_window(day):
    """Whether a day of the month falls in the dispatch window, which runs from day 8 to day 25 and includes both."""
    return 8 <= day <= 25


RETURN_TIERS = ((3700, 43), (6400, 128), (80000, 242))


def return_fee(cents):
    """Fee in cents for a return of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in RETURN_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * RETURN_TIERS[-1][1] // 10000


def share_exchange(part, whole):
    """What share of the whole a exchange part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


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


CLAIM_MIN = 270
CLAIM_MAX = 3670


def clamp_claim(value):
    """Keep a claim amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CLAIM_MIN:
        return CLAIM_MIN
    if value > CLAIM_MAX:
        return CLAIM_MAX
    return value
