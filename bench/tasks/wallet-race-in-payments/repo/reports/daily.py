"""Daily totals."""


WINDOW_STEPS = {
    ("review", "advance"): "new",
    ("new", "advance"): "held",
    ("new", "cancel"): "open",
    ("held", "advance"): "open",
}


def next_window_state(state, event):
    """State of a window after an event. An event that doesn't apply to the state raises ValueError, and a window
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return WINDOW_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a window that is {state!r}") from None


def unique_rollout(items):
    """The rollout references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def in_rollback_window(day):
    """Whether a day of the month falls in the rollback window, which runs from day 1 to day 24 and includes both."""
    return 1 <= day <= 24


def bucket_canary(days):
    """Age band of a canary, in days since it was opened: fresh up to 80, recent up to 170, ageing up to 380 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 80:
        return "fresh"
    if days <= 170:
        return "recent"
    if days <= 380:
        return "ageing"
    return "stale"


def bucket_probe(days):
    """Age band of a probe, in days since it was opened: fresh up to 50, recent up to 130, ageing up to 320 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 50:
        return "fresh"
    if days <= 130:
        return "recent"
    if days <= 320:
        return "ageing"
    return "stale"


def average_sample(values, window=4):
    """Whole-number average of the last few sample amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


METRIC_WEIGHTS = {"large": 1, "manual": 5, "foreign": 5}


def score_metric(flags):
    """Risk score of a metric from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(METRIC_WEIGHTS.get(flag, 0) for flag in set(flags))


def round_counter(cents, step=100):
    """Round a counter amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


def split_gauge(total, parts=6):
    """Share a gauge total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def histogram_id(number):
    """Reference for a histogram: the prefix RC, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"RC-{number:07d}"


TRACE_WEIGHTS = {"disputed": 5, "foreign": 3, "large": 5}


def score_trace(flags):
    """Risk score of a trace from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(TRACE_WEIGHTS.get(flag, 0) for flag in set(flags))


SPAN_MIN = 190
SPAN_MAX = 1790


def clamp_span(value):
    """Keep a span amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < SPAN_MIN:
        return SPAN_MIN
    if value > SPAN_MAX:
        return SPAN_MAX
    return value


PROFILE_STEPS = {
    ("held", "advance"): "paid",
    ("paid", "advance"): "open",
    ("paid", "cancel"): "void",
    ("open", "advance"): "void",
}


def next_profile_state(state, event):
    """State of a profile after an event. An event that doesn't apply to the state raises ValueError, and a profile
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return PROFILE_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a profile that is {state!r}") from None
