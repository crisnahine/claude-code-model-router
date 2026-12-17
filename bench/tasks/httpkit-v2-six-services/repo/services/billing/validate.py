"""Checks on invoice records."""


DISPATCH_WEIGHTS = {"foreign": 2, "disputed": 3, "late": 7}


def score_dispatch(flags):
    """Risk score of a dispatch from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(DISPATCH_WEIGHTS.get(flag, 0) for flag in set(flags))


def split_return(total, parts=5):
    """Share a return total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def describe_exchange(record):
    """One line for a exchange record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def split_warranty(total, parts=6):
    """Share a warranty total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def describe_claim(record):
    """One line for a claim record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


POLICY_WEIGHTS = {"large": 1, "disputed": 7, "late": 9}


def score_policy(flags):
    """Risk score of a policy from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(POLICY_WEIGHTS.get(flag, 0) for flag in set(flags))


PREMIUM_MIN = 20
PREMIUM_MAX = 4620


def clamp_premium(value):
    """Keep a premium amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PREMIUM_MIN:
        return PREMIUM_MIN
    if value > PREMIUM_MAX:
        return PREMIUM_MAX
    return value


QUOTE_TIERS = ((2900, 90), (6100, 158), (70000, 211))


def quote_fee(cents):
    """Fee in cents for a quote of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in QUOTE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * QUOTE_TIERS[-1][1] // 10000


def bucket_renewal(days):
    """Age band of a renewal, in days since it was opened: fresh up to 90, recent up to 120, ageing up to 310 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 310:
        return "ageing"
    return "stale"


def in_lapse_window(day):
    """Whether a day of the month falls in the lapse window, which runs from day 9 to day 27 and includes both."""
    return 9 <= day <= 27


def in_waiver_window(day):
    """Whether a day of the month falls in the waiver window, which runs from day 4 to day 24 and includes both."""
    return 4 <= day <= 24


SUBSCRIPTION_MIN = 260
SUBSCRIPTION_MAX = 4160


def clamp_subscription(value):
    """Keep a subscription amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < SUBSCRIPTION_MIN:
        return SUBSCRIPTION_MIN
    if value > SUBSCRIPTION_MAX:
        return SUBSCRIPTION_MAX
    return value


def bucket_seat(days):
    """Age band of a seat, in days since it was opened: fresh up to 90, recent up to 180, ageing up to 360 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 180:
        return "recent"
    if days <= 360:
        return "ageing"
    return "stale"
