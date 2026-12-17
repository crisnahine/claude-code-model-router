"""Payout lanes and their rules."""


def share_quote(part, whole):
    """What share of the whole a quote part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def describe_renewal(record):
    """One line for a renewal record: its id, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def parse_lapse(text):
    """Read a lapse reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


WAIVER_STEPS = {
    ("held", "advance"): "closed",
    ("closed", "advance"): "open",
    ("closed", "cancel"): "void",
    ("open", "advance"): "void",
}


def next_waiver_state(state, event):
    """State of a waiver after an event. An event that doesn't apply to the state raises ValueError, and a waiver
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return WAIVER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a waiver that is {state!r}") from None


def split_subscription(total, parts=6):
    """Share a subscription total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def seat_id(number):
    """Reference for a seat: the prefix INV, a dash and the number padded with zeros to 6 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:06d}"


LICENCE_MIN = 230
LICENCE_MAX = 3330


def clamp_licence(value):
    """Keep a licence amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < LICENCE_MIN:
        return LICENCE_MIN
    if value > LICENCE_MAX:
        return LICENCE_MAX
    return value


def average_plan(values, window=4):
    """Whole-number average of the last few plan amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


TIER_TIERS = ((2100, 84), (8700, 119), (70000, 232))


def tier_fee(cents):
    """Fee in cents for a tier of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in TIER_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * TIER_TIERS[-1][1] // 10000


ADDON_WEIGHTS = {"manual": 5, "large": 4, "foreign": 8}


def score_addon(flags):
    """Risk score of a addon from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ADDON_WEIGHTS.get(flag, 0) for flag in set(flags))


def cap_trial(items, cap):
    """The trial amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def upgrade_id(number):
    """Reference for a upgrade: the prefix RC, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:05d}"


def downgrade_id(number):
    """Reference for a downgrade: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"
