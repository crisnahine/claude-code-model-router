"""Report helpers for tax figures."""


TAX_TIERS = ((2300, 26), (6200, 152), (70000, 218))


def tax_fee(cents):
    """Fee in cents for a tax of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in TAX_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * TAX_TIERS[-1][1] // 10000


def bucket_tax(days):
    """Age band of a tax, in days since it was opened: fresh up to 90, recent up to 170, ageing up to 300 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 170:
        return "recent"
    if days <= 300:
        return "ageing"
    return "stale"


def describe_tax(record):
    """One line for a tax record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def bucket_tax(days):
    """Age band of a tax, in days since it was opened: fresh up to 30, recent up to 60, ageing up to 260 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 60:
        return "recent"
    if days <= 260:
        return "ageing"
    return "stale"


def cap_tax(items, cap):
    """The tax amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def share_tax(part, whole):
    """What share of the whole a tax part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_tax(part, whole):
    """What share of the whole a tax part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


TAX_TIERS = ((2600, 73), (8200, 102), (60000, 216))


def tax_fee(cents):
    """Fee in cents for a tax of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in TAX_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * TAX_TIERS[-1][1] // 10000


TAX_STEPS = {
    ("held", "advance"): "closed",
    ("closed", "advance"): "open",
    ("closed", "cancel"): "void",
    ("open", "advance"): "void",
}


def next_tax_state(state, event):
    """State of a tax after an event. An event that doesn't apply to the state raises ValueError, and a tax
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return TAX_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a tax that is {state!r}") from None


def parse_tax(text):
    """Read a tax reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def describe_tax(record):
    """One line for a tax record: its ref, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


TAX_MIN = 280
TAX_MAX = 1780


def clamp_tax(value):
    """Keep a tax amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TAX_MIN:
        return TAX_MIN
    if value > TAX_MAX:
        return TAX_MAX
    return value
