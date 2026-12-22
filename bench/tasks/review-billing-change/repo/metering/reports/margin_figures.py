"""Report helpers for margin figures."""


def split_margin(total, parts=2):
    """Share a margin total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


MARGIN_WEIGHTS = {"foreign": 5, "large": 2, "late": 4}


def score_margin(flags):
    """Risk score of a margin from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MARGIN_WEIGHTS.get(flag, 0) for flag in set(flags))


def unique_margin(items):
    """The margin references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def share_margin(part, whole):
    """What share of the whole a margin part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def margin_check_digit(text):
    """Check digit for a margin reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def average_margin(values, window=4):
    """Whole-number average of the last few margin amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def margin_check_digit(text):
    """Check digit for a margin reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


MARGIN_WEIGHTS = {"manual": 5, "large": 7, "foreign": 6}


def score_margin(flags):
    """Risk score of a margin from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(MARGIN_WEIGHTS.get(flag, 0) for flag in set(flags))


def split_margin(total, parts=5):
    """Share a margin total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def round_margin(cents, step=100):
    """Round a margin amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_margin(total, parts=5):
    """Share a margin total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def round_margin(cents, step=25):
    """Round a margin amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


MARGIN_MIN = 70
MARGIN_MAX = 4470


def clamp_margin(value):
    """Keep a margin amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < MARGIN_MIN:
        return MARGIN_MIN
    if value > MARGIN_MAX:
        return MARGIN_MAX
    return value


def margin_check_digit(text):
    """Check digit for a margin reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9
