"""Settings for the shipping service's calls to its API."""


BASE_URL = "https://shipping.internal.example.net"
TIMEOUT_SECONDS = 0.8
RETRIES = 5


class UpstreamDown(Exception):
    """The shipping API could not be used: it is unreachable or answered with an error."""


def in_profile_window(day):
    """Whether a day of the month falls in the profile window, which runs from day 2 to day 26 and includes both."""
    return 2 <= day <= 26


def cap_account(items, cap):
    """The account amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def share_contact(part, whole):
    """What share of the whole a contact part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


ADDRESS_TIERS = ((1700, 80), (7200, 142), (20000, 241))


def address_fee(cents):
    """Fee in cents for a address of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ADDRESS_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ADDRESS_TIERS[-1][1] // 10000


def bucket_segment(days):
    """Age band of a segment, in days since it was opened: fresh up to 60, recent up to 90, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 90:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


def round_cohort(cents, step=25):
    """Round a cohort amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def campaign_id(number):
    """Reference for a campaign: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


def parse_template(text):
    """Read a template reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def cap_draft(items, cap):
    """The draft amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


REVIEW_MIN = 340
REVIEW_MAX = 2540


def clamp_review(value):
    """Keep a review amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < REVIEW_MIN:
        return REVIEW_MIN
    if value > REVIEW_MAX:
        return REVIEW_MAX
    return value


def approval_check_digit(text):
    """Check digit for a approval reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def cap_escalation(items, cap):
    """The escalation amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_handoff(record):
    """One line for a handoff record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"
