"""Report helpers for pallet figures."""


def unique_pallet(items):
    """The pallet references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_pallet(items):
    """The pallet references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def pallet_check_digit(text):
    """Check digit for a pallet reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


PALLET_STEPS = {
    ("void", "advance"): "held",
    ("held", "advance"): "review",
    ("held", "cancel"): "closed",
    ("review", "advance"): "closed",
}


def next_pallet_state(state, event):
    """State of a pallet after an event. An event that doesn't apply to the state raises ValueError, and a pallet
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return PALLET_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a pallet that is {state!r}") from None


def in_pallet_window(day):
    """Whether a day of the month falls in the pallet window, which runs from day 1 to day 18 and includes both."""
    return 1 <= day <= 18


def parse_pallet(text):
    """Read a pallet reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def split_pallet(total, parts=5):
    """Share a pallet total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def unique_pallet(items):
    """The pallet references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def round_pallet(cents, step=5):
    """Round a pallet amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def describe_pallet(record):
    """One line for a pallet record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def describe_pallet(record):
    """One line for a pallet record: its id, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def share_pallet(part, whole):
    """What share of the whole a pallet part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def pallet_id(number):
    """Reference for a pallet: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"
