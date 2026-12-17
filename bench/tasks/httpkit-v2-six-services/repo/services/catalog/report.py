"""Report lines for product records."""


SAMPLE_TIERS = ((1900, 49), (9000, 157), (20000, 215))


def sample_fee(cents):
    """Fee in cents for a sample of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SAMPLE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SAMPLE_TIERS[-1][1] // 10000


def split_metric(total, parts=6):
    """Share a metric total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def parse_counter(text):
    """Read a counter reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def gauge_id(number):
    """Reference for a gauge: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def in_histogram_window(day):
    """Whether a day of the month falls in the histogram window, which runs from day 5 to day 15 and includes both."""
    return 5 <= day <= 15


TRACE_MIN = 60
TRACE_MAX = 3060


def clamp_trace(value):
    """Keep a trace amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TRACE_MIN:
        return TRACE_MIN
    if value > TRACE_MAX:
        return TRACE_MAX
    return value


def share_span(part, whole):
    """What share of the whole a span part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


PROFILE_WEIGHTS = {"partial": 3, "manual": 5, "disputed": 7}


def score_profile(flags):
    """Risk score of a profile from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PROFILE_WEIGHTS.get(flag, 0) for flag in set(flags))


def unique_account(items):
    """The account references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def contact_check_digit(text):
    """Check digit for a contact reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


ADDRESS_TIERS = ((3400, 71), (6400, 137), (20000, 202))


def address_fee(cents):
    """Fee in cents for a address of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ADDRESS_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ADDRESS_TIERS[-1][1] // 10000


def round_segment(cents, step=100):
    """Round a segment amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def cohort_check_digit(text):
    """Check digit for a cohort reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def share_campaign(part, whole):
    """What share of the whole a campaign part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole
