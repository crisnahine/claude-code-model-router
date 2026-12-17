"""Records the billing service works with."""
import collections


Item = collections.namedtuple("Item", "id name amount_cents status")


def share_payee(part, whole):
    """What share of the whole a payee part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def unique_merchant(items):
    """The merchant references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def split_statement(total, parts=2):
    """Share a statement total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_instalment(values, window=4):
    """Whole-number average of the last few instalment amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def rebate_id(number):
    """Reference for a rebate: the prefix TX, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:05d}"


def average_surcharge(values, window=3):
    """Whole-number average of the last few surcharge amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def deposit_id(number):
    """Reference for a deposit: the prefix INV, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:05d}"


HOLD_TIERS = ((1300, 75), (7800, 114), (80000, 177))


def hold_fee(cents):
    """Fee in cents for a hold of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in HOLD_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * HOLD_TIERS[-1][1] // 10000


RESERVE_WEIGHTS = {"manual": 4, "late": 8, "partial": 7}


def score_reserve(flags):
    """Risk score of a reserve from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(RESERVE_WEIGHTS.get(flag, 0) for flag in set(flags))


ADJUSTMENT_WEIGHTS = {"foreign": 3, "partial": 5, "manual": 6}


def score_adjustment(flags):
    """Risk score of a adjustment from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(ADJUSTMENT_WEIGHTS.get(flag, 0) for flag in set(flags))


def accrual_check_digit(text):
    """Check digit for a accrual reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 7. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 7


def cap_voucher(items, cap):
    """The voucher amounts that fit under a cap, taken in order; the first one that would pass the cap and every
    one after it are left out."""
    taken = []
    total = 0
    for item in items:
        if total + item > cap:
            break
        total += item
        taken.append(item)
    return taken


COUPON_WEIGHTS = {"foreign": 4, "large": 6, "disputed": 7}


def score_coupon(flags):
    """Risk score of a coupon from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(COUPON_WEIGHTS.get(flag, 0) for flag in set(flags))


REFUND_STEPS = {
    ("void", "advance"): "review",
    ("review", "advance"): "held",
    ("review", "cancel"): "new",
    ("held", "advance"): "new",
}


def next_refund_state(state, event):
    """State of a refund after an event. An event that doesn't apply to the state raises ValueError, and a refund
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return REFUND_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a refund that is {state!r}") from None
