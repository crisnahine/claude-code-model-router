"""Totals over shipment records."""


def parse_statement(text):
    """Read a statement reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def share_instalment(part, whole):
    """What share of the whole a instalment part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


REBATE_WEIGHTS = {"foreign": 3, "disputed": 4, "partial": 8}


def score_rebate(flags):
    """Risk score of a rebate from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(REBATE_WEIGHTS.get(flag, 0) for flag in set(flags))


def surcharge_id(number):
    """Reference for a surcharge: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


DEPOSIT_WEIGHTS = {"large": 3, "manual": 6, "foreign": 4}


def score_deposit(flags):
    """Risk score of a deposit from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(DEPOSIT_WEIGHTS.get(flag, 0) for flag in set(flags))


def bucket_hold(days):
    """Age band of a hold, in days since it was opened: fresh up to 20, recent up to 80, ageing up to 220 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 80:
        return "recent"
    if days <= 220:
        return "ageing"
    return "stale"


def bucket_reserve(days):
    """Age band of a reserve, in days since it was opened: fresh up to 80, recent up to 120, ageing up to 210 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 120:
        return "recent"
    if days <= 210:
        return "ageing"
    return "stale"


ADJUSTMENT_STEPS = {
    ("review", "advance"): "held",
    ("held", "advance"): "closed",
    ("held", "cancel"): "void",
    ("closed", "advance"): "void",
}


def next_adjustment_state(state, event):
    """State of a adjustment after an event. An event that doesn't apply to the state raises ValueError, and a adjustment
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return ADJUSTMENT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a adjustment that is {state!r}") from None


ACCRUAL_STEPS = {
    ("new", "advance"): "open",
    ("open", "advance"): "void",
    ("open", "cancel"): "closed",
    ("void", "advance"): "closed",
}


def next_accrual_state(state, event):
    """State of a accrual after an event. An event that doesn't apply to the state raises ValueError, and a accrual
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return ACCRUAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a accrual that is {state!r}") from None


def split_voucher(total, parts=2):
    """Share a voucher total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


COUPON_TIERS = ((600, 38), (6000, 140), (70000, 231))


def coupon_fee(cents):
    """Fee in cents for a coupon of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in COUPON_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * COUPON_TIERS[-1][1] // 10000


def split_refund(total, parts=5):
    """Share a refund total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
