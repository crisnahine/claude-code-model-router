"""Settings for the billing service's calls to its API."""


BASE_URL = "https://billing.internal.example.net"
TIMEOUT_SECONDS = 3


class UpstreamDown(Exception):
    """The billing API could not be used: it is unreachable or answered with an error."""


def share_package(part, whole):
    """What share of the whole a package part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def mirror_check_digit(text):
    """Check digit for a mirror reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


SNAPSHOT_STEPS = {
    ("closed", "advance"): "review",
    ("review", "advance"): "open",
    ("review", "cancel"): "new",
    ("open", "advance"): "new",
}


def next_snapshot_state(state, event):
    """State of a snapshot after an event. An event that doesn't apply to the state raises ValueError, and a snapshot
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return SNAPSHOT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a snapshot that is {state!r}") from None


def round_archive(cents, step=5):
    """Round a archive amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_restore(total, parts=3):
    """Share a restore total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def round_replica(cents, step=5):
    """Round a replica amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


SHARD_MIN = 210
SHARD_MAX = 4910


def clamp_shard(value):
    """Keep a shard amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < SHARD_MIN:
        return SHARD_MIN
    if value > SHARD_MAX:
        return SHARD_MAX
    return value


PARTITION_MIN = 50
PARTITION_MAX = 850


def clamp_partition(value):
    """Keep a partition amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PARTITION_MIN:
        return PARTITION_MIN
    if value > PARTITION_MAX:
        return PARTITION_MAX
    return value


def index_check_digit(text):
    """Check digit for a index reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def share_settlement(part, whole):
    """What share of the whole a settlement part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


CHARGEBACK_MIN = 230
CHARGEBACK_MAX = 1630


def clamp_chargeback(value):
    """Keep a chargeback amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CHARGEBACK_MIN:
        return CHARGEBACK_MIN
    if value > CHARGEBACK_MAX:
        return CHARGEBACK_MAX
    return value


def share_dispute(part, whole):
    """What share of the whole a dispute part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


INVOICE_TIERS = ((2900, 72), (8300, 118), (50000, 236))


def invoice_fee(cents):
    """Fee in cents for a invoice of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in INVOICE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * INVOICE_TIERS[-1][1] // 10000
