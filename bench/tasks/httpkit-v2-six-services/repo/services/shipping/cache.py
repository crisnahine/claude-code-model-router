"""Keeping recent shipment records."""


def split_sample(total, parts=2):
    """Share a sample total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


METRIC_WEIGHTS = {"foreign": 5, "manual": 8, "late": 9}


def score_metric(flags):
    """Risk score of a metric from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(METRIC_WEIGHTS.get(flag, 0) for flag in set(flags))


def cap_counter(items, cap):
    """The counter amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


GAUGE_WEIGHTS = {"manual": 1, "partial": 6, "disputed": 4}


def score_gauge(flags):
    """Risk score of a gauge from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(GAUGE_WEIGHTS.get(flag, 0) for flag in set(flags))


def unique_histogram(items):
    """The histogram references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def describe_trace(record):
    """One line for a trace record: its code, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


SPAN_TIERS = ((2800, 57), (7500, 104), (60000, 232))


def span_fee(cents):
    """Fee in cents for a span of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SPAN_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SPAN_TIERS[-1][1] // 10000


PROFILE_WEIGHTS = {"late": 2, "large": 4, "disputed": 9}


def score_profile(flags):
    """Risk score of a profile from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PROFILE_WEIGHTS.get(flag, 0) for flag in set(flags))


def bucket_account(days):
    """Age band of a account, in days since it was opened: fresh up to 50, recent up to 90, ageing up to 300 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 300:
        return "ageing"
    return "stale"


CONTACT_TIERS = ((2600, 79), (6800, 133), (30000, 244))


def contact_fee(cents):
    """Fee in cents for a contact of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in CONTACT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * CONTACT_TIERS[-1][1] // 10000


def unique_address(items):
    """The address references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_segment(values, window=2):
    """Whole-number average of the last few segment amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def cohort_check_digit(text):
    """Check digit for a cohort reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11
