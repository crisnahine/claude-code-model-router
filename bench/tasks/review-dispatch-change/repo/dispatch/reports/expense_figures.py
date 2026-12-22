"""Report helpers for expense figures."""


def in_expense_window(day):
    """Whether a day of the month falls in the expense window, which runs from day 4 to day 15 and includes both."""
    return 4 <= day <= 15


def split_expense(total, parts=4):
    """Share a expense total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def bucket_expense(days):
    """Age band of a expense, in days since it was opened: fresh up to 20, recent up to 80, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 80:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


EXPENSE_TIERS = ((2200, 77), (7300, 128), (80000, 168))


def expense_fee(cents):
    """Fee in cents for a expense of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in EXPENSE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * EXPENSE_TIERS[-1][1] // 10000


EXPENSE_TIERS = ((600, 46), (8600, 117), (50000, 166))


def expense_fee(cents):
    """Fee in cents for a expense of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in EXPENSE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * EXPENSE_TIERS[-1][1] // 10000


def share_expense(part, whole):
    """What share of the whole a expense part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def expense_check_digit(text):
    """Check digit for a expense reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def bucket_expense(days):
    """Age band of a expense, in days since it was opened: fresh up to 80, recent up to 130, ageing up to 230 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 230:
        return "ageing"
    return "stale"


def round_expense(cents, step=5):
    """Round a expense amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def bucket_expense(days):
    """Age band of a expense, in days since it was opened: fresh up to 30, recent up to 60, ageing up to 250 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 30:
        return "fresh"
    if days <= 60:
        return "recent"
    if days <= 250:
        return "ageing"
    return "stale"


def expense_check_digit(text):
    """Check digit for a expense reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 11. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 11


def expense_id(number):
    """Reference for a expense: the prefix PO, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:05d}"


def average_expense(values, window=2):
    """Whole-number average of the last few expense amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
