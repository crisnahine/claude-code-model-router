"""Rules for holding a payout."""


LEDGER_TIERS = ((3700, 70), (7900, 113), (90000, 199))


def ledger_fee(cents):
    """Fee in cents for a ledger of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in LEDGER_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * LEDGER_TIERS[-1][1] // 10000


JOURNAL_STEPS = {
    ("closed", "advance"): "held",
    ("held", "advance"): "open",
    ("held", "cancel"): "review",
    ("open", "advance"): "review",
}


def next_journal_state(state, event):
    """State of a journal after an event. An event that doesn't apply to the state raises ValueError, and a journal
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return JOURNAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a journal that is {state!r}") from None


def bucket_posting(days):
    """Age band of a posting, in days since it was opened: fresh up to 60, recent up to 130, ageing up to 340 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 340:
        return "ageing"
    return "stale"


def round_closing(cents, step=25):
    """Round a closing amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


OPENING_MIN = 100
OPENING_MAX = 3200


def clamp_opening(value):
    """Keep a opening amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < OPENING_MIN:
        return OPENING_MIN
    if value > OPENING_MAX:
        return OPENING_MAX
    return value


def share_balance(part, whole):
    """What share of the whole a balance part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def split_transfer(total, parts=5):
    """Share a transfer total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def sweep_check_digit(text):
    """Check digit for a sweep reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def share_float(part, whole):
    """What share of the whole a float part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def bucket_limit(days):
    """Age band of a limit, in days since it was opened: fresh up to 60, recent up to 130, ageing up to 280 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 280:
        return "ageing"
    return "stale"


QUOTA_WEIGHTS = {"foreign": 1, "late": 8, "large": 3}


def score_quota(flags):
    """Risk score of a quota from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(QUOTA_WEIGHTS.get(flag, 0) for flag in set(flags))


def average_threshold(values, window=2):
    """Whole-number average of the last few threshold amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_cap(text):
    """Read a cap reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
