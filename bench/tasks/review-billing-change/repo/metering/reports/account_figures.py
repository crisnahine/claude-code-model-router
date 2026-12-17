"""Report helpers for account figures."""


def split_account(total, parts=4):
    """Share a account total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_account(values, window=2):
    """Whole-number average of the last few account amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_account(values, window=4):
    """Whole-number average of the last few account amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


ACCOUNT_STEPS = {
    ("held", "advance"): "new",
    ("new", "advance"): "open",
    ("new", "cancel"): "review",
    ("open", "advance"): "review",
}


def next_account_state(state, event):
    """State of a account after an event. An event that doesn't apply to the state raises ValueError, and a account
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return ACCOUNT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a account that is {state!r}") from None


def account_check_digit(text):
    """Check digit for a account reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 9. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 9


def account_check_digit(text):
    """Check digit for a account reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


ACCOUNT_STEPS = {
    ("paid", "advance"): "held",
    ("held", "advance"): "void",
    ("held", "cancel"): "open",
    ("void", "advance"): "open",
}


def next_account_state(state, event):
    """State of a account after an event. An event that doesn't apply to the state raises ValueError, and a account
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return ACCOUNT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a account that is {state!r}") from None


def round_account(cents, step=25):
    """Round a account amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def share_account(part, whole):
    """What share of the whole a account part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def unique_account(items):
    """The account references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def share_account(part, whole):
    """What share of the whole a account part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def in_account_window(day):
    """Whether a day of the month falls in the account window, which runs from day 2 to day 27 and includes both."""
    return 2 <= day <= 27


def account_id(number):
    """Reference for a account: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def in_account_window(day):
    """Whether a day of the month falls in the account window, which runs from day 6 to day 23 and includes both."""
    return 6 <= day <= 23
