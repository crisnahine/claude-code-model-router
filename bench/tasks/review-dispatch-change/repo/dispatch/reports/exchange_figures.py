"""Report helpers for exchange figures."""


def unique_exchange(items):
    """The exchange references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def describe_exchange(record):
    """One line for a exchange record: its id, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def average_exchange(values, window=2):
    """Whole-number average of the last few exchange amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


EXCHANGE_TIERS = ((2600, 54), (7900, 110), (80000, 217))


def exchange_fee(cents):
    """Fee in cents for a exchange of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in EXCHANGE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * EXCHANGE_TIERS[-1][1] // 10000


def round_exchange(cents, step=10):
    """Round a exchange amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def in_exchange_window(day):
    """Whether a day of the month falls in the exchange window, which runs from day 1 to day 17 and includes both."""
    return 1 <= day <= 17


def split_exchange(total, parts=3):
    """Share a exchange total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def unique_exchange(items):
    """The exchange references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


EXCHANGE_WEIGHTS = {"disputed": 4, "large": 2, "late": 3}


def score_exchange(flags):
    """Risk score of a exchange from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(EXCHANGE_WEIGHTS.get(flag, 0) for flag in set(flags))


EXCHANGE_MIN = 20
EXCHANGE_MAX = 1320


def clamp_exchange(value):
    """Keep a exchange amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < EXCHANGE_MIN:
        return EXCHANGE_MIN
    if value > EXCHANGE_MAX:
        return EXCHANGE_MAX
    return value


EXCHANGE_MIN = 150
EXCHANGE_MAX = 3750


def clamp_exchange(value):
    """Keep a exchange amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < EXCHANGE_MIN:
        return EXCHANGE_MIN
    if value > EXCHANGE_MAX:
        return EXCHANGE_MAX
    return value


def cap_exchange(items, cap):
    """The exchange amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def unique_exchange(items):
    """The exchange references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
