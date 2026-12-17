"""Report helpers for manifest figures."""


def describe_manifest(record):
    """One line for a manifest record: its id, the amount in major units and the currency, with GBP when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'GBP')}"


def unique_manifest(items):
    """The manifest references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def average_manifest(values, window=3):
    """Whole-number average of the last few manifest amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def round_manifest(cents, step=50):
    """Round a manifest amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def round_manifest(cents, step=100):
    """Round a manifest amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def cap_manifest(items, cap):
    """The manifest amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def average_manifest(values, window=2):
    """Whole-number average of the last few manifest amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


MANIFEST_TIERS = ((1600, 66), (8300, 140), (40000, 257))


def manifest_fee(cents):
    """Fee in cents for a manifest of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in MANIFEST_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * MANIFEST_TIERS[-1][1] // 10000


MANIFEST_MIN = 360
MANIFEST_MAX = 1460


def clamp_manifest(value):
    """Keep a manifest amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < MANIFEST_MIN:
        return MANIFEST_MIN
    if value > MANIFEST_MAX:
        return MANIFEST_MAX
    return value


def manifest_id(number):
    """Reference for a manifest: the prefix RC, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:05d}"


def manifest_id(number):
    """Reference for a manifest: the prefix PO, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:07d}"


def manifest_id(number):
    """Reference for a manifest: the prefix TX, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:08d}"


def cap_manifest(items, cap):
    """The manifest amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


def split_manifest(total, parts=5):
    """Share a manifest total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
