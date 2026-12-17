"""Report helpers for upgrade figures."""


def average_upgrade(values, window=3):
    """Whole-number average of the last few upgrade amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def bucket_upgrade(days):
    """Age band of a upgrade, in days since it was opened: fresh up to 80, recent up to 110, ageing up to 370 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 110:
        return "recent"
    if days <= 370:
        return "ageing"
    return "stale"


def share_upgrade(part, whole):
    """What share of the whole a upgrade part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


UPGRADE_TIERS = ((2700, 46), (7400, 132), (60000, 187))


def upgrade_fee(cents):
    """Fee in cents for a upgrade of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in UPGRADE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * UPGRADE_TIERS[-1][1] // 10000


def cap_upgrade(items, cap):
    """The upgrade amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def parse_upgrade(text):
    """Read a upgrade reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def in_upgrade_window(day):
    """Whether a day of the month falls in the upgrade window, which runs from day 9 to day 25 and includes both."""
    return 9 <= day <= 25


UPGRADE_WEIGHTS = {"late": 1, "manual": 4, "foreign": 3}


def score_upgrade(flags):
    """Risk score of a upgrade from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(UPGRADE_WEIGHTS.get(flag, 0) for flag in set(flags))


def share_upgrade(part, whole):
    """What share of the whole a upgrade part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_upgrade(record):
    """One line for a upgrade record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


UPGRADE_WEIGHTS = {"large": 4, "late": 5, "foreign": 8}


def score_upgrade(flags):
    """Risk score of a upgrade from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(UPGRADE_WEIGHTS.get(flag, 0) for flag in set(flags))


def average_upgrade(values, window=2):
    """Whole-number average of the last few upgrade amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def cap_upgrade(items, cap):
    """The upgrade amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_upgrade(record):
    """One line for a upgrade record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"
