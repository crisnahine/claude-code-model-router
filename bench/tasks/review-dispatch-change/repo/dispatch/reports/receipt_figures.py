"""Report helpers for receipt figures."""


def unique_receipt(items):
    """The receipt references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_receipt(items):
    """The receipt references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def share_receipt(part, whole):
    """What share of the whole a receipt part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


RECEIPT_STEPS = {
    ("new", "advance"): "closed",
    ("closed", "advance"): "held",
    ("closed", "cancel"): "void",
    ("held", "advance"): "void",
}


def next_receipt_state(state, event):
    """State of a receipt after an event. An event that doesn't apply to the state raises ValueError, and a receipt
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return RECEIPT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a receipt that is {state!r}") from None


def split_receipt(total, parts=6):
    """Share a receipt total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


RECEIPT_TIERS = ((900, 28), (9000, 96), (80000, 239))


def receipt_fee(cents):
    """Fee in cents for a receipt of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in RECEIPT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * RECEIPT_TIERS[-1][1] // 10000


def receipt_id(number):
    """Reference for a receipt: the prefix RC, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:07d}"


def unique_receipt(items):
    """The receipt references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


RECEIPT_WEIGHTS = {"disputed": 5, "foreign": 8, "large": 4}


def score_receipt(flags):
    """Risk score of a receipt from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(RECEIPT_WEIGHTS.get(flag, 0) for flag in set(flags))


RECEIPT_STEPS = {
    ("paid", "advance"): "held",
    ("held", "advance"): "void",
    ("held", "cancel"): "new",
    ("void", "advance"): "new",
}


def next_receipt_state(state, event):
    """State of a receipt after an event. An event that doesn't apply to the state raises ValueError, and a receipt
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return RECEIPT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a receipt that is {state!r}") from None


def describe_receipt(record):
    """One line for a receipt record: its code, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def average_receipt(values, window=4):
    """Whole-number average of the last few receipt amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
