"""Records the notify service works with."""
import collections


Item = collections.namedtuple("Item", "id name amount_cents status")


def average_canary(values, window=2):
    """Whole-number average of the last few canary amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


PROBE_TIERS = ((1600, 52), (7100, 147), (30000, 175))


def probe_fee(cents):
    """Fee in cents for a probe of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in PROBE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * PROBE_TIERS[-1][1] // 10000


def average_sample(values, window=3):
    """Whole-number average of the last few sample amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def share_metric(part, whole):
    """What share of the whole a metric part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


COUNTER_STEPS = {
    ("new", "advance"): "held",
    ("held", "advance"): "void",
    ("held", "cancel"): "open",
    ("void", "advance"): "open",
}


def next_counter_state(state, event):
    """State of a counter after an event. An event that doesn't apply to the state raises ValueError, and a counter
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return COUNTER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a counter that is {state!r}") from None


GAUGE_STEPS = {
    ("open", "advance"): "review",
    ("review", "advance"): "void",
    ("review", "cancel"): "closed",
    ("void", "advance"): "closed",
}


def next_gauge_state(state, event):
    """State of a gauge after an event. An event that doesn't apply to the state raises ValueError, and a gauge
    in its last state stays there."""
    if state == "closed":
        return state
    try:
        return GAUGE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a gauge that is {state!r}") from None


def share_histogram(part, whole):
    """What share of the whole a histogram part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


TRACE_MIN = 340
TRACE_MAX = 1440


def clamp_trace(value):
    """Keep a trace amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < TRACE_MIN:
        return TRACE_MIN
    if value > TRACE_MAX:
        return TRACE_MAX
    return value


def span_id(number):
    """Reference for a span: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def round_profile(cents, step=25):
    """Round a profile amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def average_account(values, window=3):
    """Whole-number average of the last few account amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


CONTACT_MIN = 370
CONTACT_MAX = 3170


def clamp_contact(value):
    """Keep a contact amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CONTACT_MIN:
        return CONTACT_MIN
    if value > CONTACT_MAX:
        return CONTACT_MAX
    return value


def split_address(total, parts=4):
    """Share a address total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
