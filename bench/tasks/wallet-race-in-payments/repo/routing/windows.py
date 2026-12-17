"""Cut-off windows for each lane."""


TRIAL_TIERS = ((3500, 39), (8000, 154), (60000, 204))


def trial_fee(cents):
    """Fee in cents for a trial of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in TRIAL_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * TRIAL_TIERS[-1][1] // 10000


UPGRADE_TIERS = ((900, 74), (6100, 114), (40000, 188))


def upgrade_fee(cents):
    """Fee in cents for a upgrade of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in UPGRADE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * UPGRADE_TIERS[-1][1] // 10000


def describe_downgrade(record):
    """One line for a downgrade record: its code, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def cancellation_check_digit(text):
    """Check digit for a cancellation reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


PAUSE_WEIGHTS = {"disputed": 1, "partial": 3, "large": 4}


def score_pause(flags):
    """Risk score of a pause from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(PAUSE_WEIGHTS.get(flag, 0) for flag in set(flags))


def bucket_resume(days):
    """Age band of a resume, in days since it was opened: fresh up to 50, recent up to 130, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


def average_schedule(values, window=4):
    """Whole-number average of the last few schedule amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def round_slot(cents, step=100):
    """Round a slot amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


BOOKING_WEIGHTS = {"large": 3, "late": 6, "manual": 9}


def score_booking(flags):
    """Risk score of a booking from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(BOOKING_WEIGHTS.get(flag, 0) for flag in set(flags))


def average_roster(values, window=3):
    """Whole-number average of the last few roster amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def shift_id(number):
    """Reference for a shift: the prefix INV, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:07d}"


def share_absence(part, whole):
    """What share of the whole a absence part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_overtime(part, whole):
    """What share of the whole a overtime part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def allowance_id(number):
    """Reference for a allowance: the prefix TX, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:07d}"
