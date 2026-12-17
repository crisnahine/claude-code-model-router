"""Report lines for profile records."""


def upgrade_id(number):
    """Reference for a upgrade: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def average_downgrade(values, window=2):
    """Whole-number average of the last few downgrade amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def unique_cancellation(items):
    """The cancellation references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_pause(values, window=3):
    """Whole-number average of the last few pause amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


RESUME_TIERS = ((3500, 49), (7700, 90), (40000, 229))


def resume_fee(cents):
    """Fee in cents for a resume of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in RESUME_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * RESUME_TIERS[-1][1] // 10000


def schedule_id(number):
    """Reference for a schedule: the prefix TX, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:05d}"


def round_slot(cents, step=5):
    """Round a slot amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


BOOKING_STEPS = {
    ("paid", "advance"): "closed",
    ("closed", "advance"): "new",
    ("closed", "cancel"): "review",
    ("new", "advance"): "review",
}


def next_booking_state(state, event):
    """State of a booking after an event. An event that doesn't apply to the state raises ValueError, and a booking
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return BOOKING_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a booking that is {state!r}") from None


ROSTER_STEPS = {
    ("held", "advance"): "closed",
    ("closed", "advance"): "new",
    ("closed", "cancel"): "open",
    ("new", "advance"): "open",
}


def next_roster_state(state, event):
    """State of a roster after an event. An event that doesn't apply to the state raises ValueError, and a roster
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return ROSTER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a roster that is {state!r}") from None


def in_shift_window(day):
    """Whether a day of the month falls in the shift window, which runs from day 8 to day 19 and includes both."""
    return 8 <= day <= 19


def bucket_absence(days):
    """Age band of a absence, in days since it was opened: fresh up to 20, recent up to 100, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 100:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


def describe_overtime(record):
    """One line for a overtime record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


ALLOWANCE_WEIGHTS = {"partial": 3, "manual": 4, "large": 8}


def score_allowance(flags):
    """Risk score of a allowance from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ALLOWANCE_WEIGHTS.get(flag, 0) for flag in set(flags))
