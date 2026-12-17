"""Counts of payouts per wallet."""


def record(store, wallet, cents):
    """Count one payout and its amount against a wallet's velocity totals, under that wallet's velocity lock."""
    key = f"vel:{wallet}"
    with store.lock(key):
        count, total = store.get(key) or [0, 0]
        store.put(key, [count + 1, total + cents])


def totals(store, wallet):
    """(payouts, cents) counted for a wallet so far."""
    count, total = store.get(f"vel:{wallet}") or [0, 0]
    return count, total

def describe_shift(record):
    """One line for a shift record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def parse_absence(text):
    """Read a absence reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


OVERTIME_STEPS = {
    ("review", "advance"): "new",
    ("new", "advance"): "void",
    ("new", "cancel"): "closed",
    ("void", "advance"): "closed",
}


def next_overtime_state(state, event):
    """State of a overtime after an event. An event that doesn't apply to the state raises ValueError, and a overtime
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return OVERTIME_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a overtime that is {state!r}") from None


def average_allowance(values, window=2):
    """Whole-number average of the last few allowance amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def expense_id(number):
    """Reference for a expense: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


RECEIPT_TIERS = ((700, 40), (7200, 106), (20000, 201))


def receipt_fee(cents):
    """Fee in cents for a receipt of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in RECEIPT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * RECEIPT_TIERS[-1][1] // 10000


def mileage_id(number):
    """Reference for a mileage: the prefix INV, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:05d}"


BUDGET_MIN = 40
BUDGET_MAX = 2740


def clamp_budget(value):
    """Keep a budget amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BUDGET_MIN:
        return BUDGET_MIN
    if value > BUDGET_MAX:
        return BUDGET_MAX
    return value


FORECAST_STEPS = {
    ("review", "advance"): "paid",
    ("paid", "advance"): "open",
    ("paid", "cancel"): "closed",
    ("open", "advance"): "closed",
}


def next_forecast_state(state, event):
    """State of a forecast after an event. An event that doesn't apply to the state raises ValueError, and a forecast
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return FORECAST_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a forecast that is {state!r}") from None


def unique_variance(items):
    """The variance references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
