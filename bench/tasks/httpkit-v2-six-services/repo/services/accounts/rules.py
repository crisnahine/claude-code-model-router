"""Business rules for profile records."""


def bucket_booking(days):
    """Age band of a booking, in days since it was opened: fresh up to 90, recent up to 120, ageing up to 360 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 360:
        return "ageing"
    return "stale"


ROSTER_MIN = 370
ROSTER_MAX = 4970


def clamp_roster(value):
    """Keep a roster amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < ROSTER_MIN:
        return ROSTER_MIN
    if value > ROSTER_MAX:
        return ROSTER_MAX
    return value


def shift_id(number):
    """Reference for a shift: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


ABSENCE_TIERS = ((2100, 64), (8300, 98), (60000, 194))


def absence_fee(cents):
    """Fee in cents for a absence of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ABSENCE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ABSENCE_TIERS[-1][1] // 10000


def describe_overtime(record):
    """One line for a overtime record: its ref, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def unique_allowance(items):
    """The allowance references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_expense(items):
    """The expense references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


RECEIPT_MIN = 270
RECEIPT_MAX = 4470


def clamp_receipt(value):
    """Keep a receipt amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < RECEIPT_MIN:
        return RECEIPT_MIN
    if value > RECEIPT_MAX:
        return RECEIPT_MAX
    return value


def in_mileage_window(day):
    """Whether a day of the month falls in the mileage window, which runs from day 1 to day 23 and includes both."""
    return 1 <= day <= 23


def split_budget(total, parts=5):
    """Share a budget total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


FORECAST_MIN = 170
FORECAST_MAX = 970


def clamp_forecast(value):
    """Keep a forecast amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < FORECAST_MIN:
        return FORECAST_MIN
    if value > FORECAST_MAX:
        return FORECAST_MAX
    return value


VARIANCE_STEPS = {
    ("paid", "advance"): "review",
    ("review", "advance"): "open",
    ("review", "cancel"): "void",
    ("open", "advance"): "void",
}


def next_variance_state(state, event):
    """State of a variance after an event. An event that doesn't apply to the state raises ValueError, and a variance
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return VARIANCE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a variance that is {state!r}") from None
