"""Running a batch of payout jobs."""
from ledger import wallet
from payouts import idempotency


def run_batch(store, batch_id, jobs):
    """Apply each (kind, *args) job once. A job already claimed under this batch is skipped. Returns the number applied,
    refused for lack of funds, and skipped."""
    applied = refused = skipped = 0
    for number, job in enumerate(jobs):
        kind, *args = job
        if not idempotency.claim(store, f"{batch_id}:{number}"):
            skipped += 1
            continue
        try:
            getattr(wallet, kind)(store, *args)
        except wallet.InsufficientFunds:
            refused += 1
        else:
            applied += 1
    return applied, refused, skipped

def parse_quota(text):
    """Read a quota reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def round_threshold(cents, step=10):
    """Round a threshold amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def describe_cap(record):
    """One line for a cap record: its code, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


FLOOR_TIERS = ((3400, 31), (8700, 152), (40000, 254))


def floor_fee(cents):
    """Fee in cents for a floor of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in FLOOR_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * FLOOR_TIERS[-1][1] // 10000


def parse_ceiling(text):
    """Read a ceiling reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def margin_check_digit(text):
    """Check digit for a margin reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def spread_check_digit(text):
    """Check digit for a spread reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def describe_discount(record):
    """One line for a discount record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


MARKUP_MIN = 100
MARKUP_MAX = 2400


def clamp_markup(value):
    """Keep a markup amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < MARKUP_MIN:
        return MARKUP_MIN
    if value > MARKUP_MAX:
        return MARKUP_MAX
    return value


def levy_id(number):
    """Reference for a levy: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"
