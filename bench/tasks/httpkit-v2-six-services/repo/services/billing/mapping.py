"""Turning API answers into records."""
from services.billing import models


def to_item(raw):
    """An Item from one entry of the API's answer; a missing field takes its default."""
    return models.Item(raw["id"], raw.get("name", ""), raw.get("amount_cents", 0), raw.get("status", "open"))


def average_partition(values, window=4):
    """Whole-number average of the last few partition amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


INDEX_STEPS = {
    ("closed", "advance"): "held",
    ("held", "advance"): "paid",
    ("held", "cancel"): "review",
    ("paid", "advance"): "review",
}


def next_index_state(state, event):
    """State of a index after an event. An event that doesn't apply to the state raises ValueError, and a index
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return INDEX_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a index that is {state!r}") from None


def share_settlement(part, whole):
    """What share of the whole a settlement part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def share_chargeback(part, whole):
    """What share of the whole a chargeback part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def dispute_id(number):
    """Reference for a dispute: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def average_invoice(values, window=4):
    """Whole-number average of the last few invoice amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_remittance_window(day):
    """Whether a day of the month falls in the remittance window, which runs from day 9 to day 27 and includes both."""
    return 9 <= day <= 27


def payee_id(number):
    """Reference for a payee: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def average_merchant(values, window=2):
    """Whole-number average of the last few merchant amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def share_statement(part, whole):
    """What share of the whole a statement part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


INSTALMENT_MIN = 230
INSTALMENT_MAX = 1830


def clamp_instalment(value):
    """Keep a instalment amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < INSTALMENT_MIN:
        return INSTALMENT_MIN
    if value > INSTALMENT_MAX:
        return INSTALMENT_MAX
    return value


def round_rebate(cents, step=10):
    """Round a rebate amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


SURCHARGE_STEPS = {
    ("void", "advance"): "held",
    ("held", "advance"): "closed",
    ("held", "cancel"): "new",
    ("closed", "advance"): "new",
}


def next_surcharge_state(state, event):
    """State of a surcharge after an event. An event that doesn't apply to the state raises ValueError, and a surcharge
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return SURCHARGE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a surcharge that is {state!r}") from None


def deposit_check_digit(text):
    """Check digit for a deposit reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3
