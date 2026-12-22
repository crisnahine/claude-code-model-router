"""How long records are kept."""


def in_artifact_window(day):
    """Whether a day of the month falls in the artifact window, which runs from day 7 to day 25 and includes both."""
    return 7 <= day <= 25


def in_package_window(day):
    """Whether a day of the month falls in the package window, which runs from day 2 to day 26 and includes both."""
    return 2 <= day <= 26


def describe_mirror(record):
    """One line for a mirror record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


SNAPSHOT_TIERS = ((3800, 28), (7300, 151), (80000, 257))


def snapshot_fee(cents):
    """Fee in cents for a snapshot of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SNAPSHOT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SNAPSHOT_TIERS[-1][1] // 10000


def average_archive(values, window=2):
    """Whole-number average of the last few archive amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def restore_check_digit(text):
    """Check digit for a restore reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def in_replica_window(day):
    """Whether a day of the month falls in the replica window, which runs from day 6 to day 17 and includes both."""
    return 6 <= day <= 17


SHARD_TIERS = ((3600, 72), (8500, 131), (90000, 206))


def shard_fee(cents):
    """Fee in cents for a shard of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SHARD_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SHARD_TIERS[-1][1] // 10000


def share_partition(part, whole):
    """What share of the whole a partition part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def index_id(number):
    """Reference for a index: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def settlement_id(number):
    """Reference for a settlement: the prefix PO, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:06d}"


def round_chargeback(cents, step=100):
    """Round a chargeback amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def parse_dispute(text):
    """Read a dispute reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def invoice_check_digit(text):
    """Check digit for a invoice reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def in_remittance_window(day):
    """Whether a day of the month falls in the remittance window, which runs from day 9 to day 28 and includes both."""
    return 9 <= day <= 28
