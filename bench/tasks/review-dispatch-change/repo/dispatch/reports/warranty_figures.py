"""Report helpers for warranty figures."""


def in_warranty_window(day):
    """Whether a day of the month falls in the warranty window, which runs from day 7 to day 27 and includes both."""
    return 7 <= day <= 27


def round_warranty(cents, step=100):
    """Round a warranty amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_warranty(total, parts=3):
    """Share a warranty total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_warranty(values, window=2):
    """Whole-number average of the last few warranty amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_warranty_window(day):
    """Whether a day of the month falls in the warranty window, which runs from day 2 to day 26 and includes both."""
    return 2 <= day <= 26


def split_warranty(total, parts=6):
    """Share a warranty total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def unique_warranty(items):
    """The warranty references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_warranty(values, window=2):
    """Whole-number average of the last few warranty amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def share_warranty(part, whole):
    """What share of the whole a warranty part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def warranty_check_digit(text):
    """Check digit for a warranty reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def cap_warranty(items, cap):
    """The warranty amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def describe_warranty(record):
    """One line for a warranty record: its ref, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


WARRANTY_WEIGHTS = {"disputed": 2, "manual": 5, "large": 6}


def score_warranty(flags):
    """Risk score of a warranty from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(WARRANTY_WEIGHTS.get(flag, 0) for flag in set(flags))


def warranty_id(number):
    """Reference for a warranty: the prefix PO, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:05d}"


def bucket_warranty(days):
    """Age band of a warranty, in days since it was opened: fresh up to 50, recent up to 120, ageing up to 320 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 320:
        return "ageing"
    return "stale"
