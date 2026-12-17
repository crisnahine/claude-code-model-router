"""Totals over invoice records."""


def in_pallet_window(day):
    """Whether a day of the month falls in the pallet window, which runs from day 4 to day 26 and includes both."""
    return 4 <= day <= 26


def share_manifest(part, whole):
    """What share of the whole a manifest part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_carrier(part, whole):
    """What share of the whole a carrier part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def in_depot_window(day):
    """Whether a day of the month falls in the depot window, which runs from day 9 to day 16 and includes both."""
    return 9 <= day <= 16


def split_route(total, parts=4):
    """Share a route total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def in_stop_window(day):
    """Whether a day of the month falls in the stop window, which runs from day 9 to day 28 and includes both."""
    return 9 <= day <= 28


def bucket_leg(days):
    """Age band of a leg, in days since it was opened: fresh up to 80, recent up to 120, ageing up to 350 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 350:
        return "ageing"
    return "stale"


def unique_dispatch(items):
    """The dispatch references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def describe_return(record):
    """One line for a return record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def cap_exchange(items, cap):
    """The exchange amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def cap_warranty(items, cap):
    """The warranty amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


CLAIM_MIN = 70
CLAIM_MAX = 2070


def clamp_claim(value):
    """Keep a claim amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CLAIM_MIN:
        return CLAIM_MIN
    if value > CLAIM_MAX:
        return CLAIM_MAX
    return value


def unique_policy(items):
    """The policy references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_premium(values, window=2):
    """Whole-number average of the last few premium amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


QUOTE_TIERS = ((3100, 48), (7300, 104), (80000, 231))


def quote_fee(cents):
    """Fee in cents for a quote of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in QUOTE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * QUOTE_TIERS[-1][1] // 10000
