"""Report helpers for route figures."""


ROUTE_TIERS = ((1900, 26), (8500, 104), (50000, 189))


def route_fee(cents):
    """Fee in cents for a route of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ROUTE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ROUTE_TIERS[-1][1] // 10000


def bucket_route(days):
    """Age band of a route, in days since it was opened: fresh up to 60, recent up to 100, ageing up to 360 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 60:
        return "fresh"
    if days <= 100:
        return "recent"
    if days <= 360:
        return "ageing"
    return "stale"


def route_id(number):
    """Reference for a route: the prefix RC, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:08d}"


ROUTE_WEIGHTS = {"large": 4, "disputed": 3, "foreign": 8}


def score_route(flags):
    """Risk score of a route from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ROUTE_WEIGHTS.get(flag, 0) for flag in set(flags))


ROUTE_TIERS = ((2100, 39), (8700, 140), (80000, 235))


def route_fee(cents):
    """Fee in cents for a route of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ROUTE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ROUTE_TIERS[-1][1] // 10000


def route_check_digit(text):
    """Check digit for a route reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def average_route(values, window=2):
    """Whole-number average of the last few route amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


ROUTE_WEIGHTS = {"foreign": 3, "manual": 8, "disputed": 8}


def score_route(flags):
    """Risk score of a route from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ROUTE_WEIGHTS.get(flag, 0) for flag in set(flags))


def in_route_window(day):
    """Whether a day of the month falls in the route window, which runs from day 8 to day 15 and includes both."""
    return 8 <= day <= 15


def unique_route(items):
    """The route references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_route(values, window=4):
    """Whole-number average of the last few route amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_route_window(day):
    """Whether a day of the month falls in the route window, which runs from day 5 to day 15 and includes both."""
    return 5 <= day <= 15


def route_id(number):
    """Reference for a route: the prefix PO, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:05d}"


def parse_route(text):
    """Read a route reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
