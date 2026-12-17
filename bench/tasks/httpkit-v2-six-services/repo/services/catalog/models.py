"""Records the catalog service works with."""
import collections


Item = collections.namedtuple("Item", "id name amount_cents status")


def average_incident(values, window=4):
    """Whole-number average of the last few incident amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_outage(text):
    """Read a outage reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


WINDOW_STEPS = {
    ("closed", "advance"): "open",
    ("open", "advance"): "held",
    ("open", "cancel"): "void",
    ("held", "advance"): "void",
}


def next_window_state(state, event):
    """State of a window after an event. An event that doesn't apply to the state raises ValueError, and a window
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return WINDOW_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a window that is {state!r}") from None


ROLLOUT_STEPS = {
    ("open", "advance"): "held",
    ("held", "advance"): "void",
    ("held", "cancel"): "paid",
    ("void", "advance"): "paid",
}


def next_rollout_state(state, event):
    """State of a rollout after an event. An event that doesn't apply to the state raises ValueError, and a rollout
    in its last state stays there."""
    if state == "paid":
        return state
    try:
        return ROLLOUT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a rollout that is {state!r}") from None


def rollback_id(number):
    """Reference for a rollback: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"


def describe_canary(record):
    """One line for a canary record: its ref, the amount in major units and the currency, with EUR when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('ref', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'EUR')}"


def share_probe(part, whole):
    """What share of the whole a probe part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


SAMPLE_TIERS = ((3000, 77), (8200, 101), (60000, 217))


def sample_fee(cents):
    """Fee in cents for a sample of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in SAMPLE_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * SAMPLE_TIERS[-1][1] // 10000


METRIC_WEIGHTS = {"manual": 2, "foreign": 6, "large": 6}


def score_metric(flags):
    """Risk score of a metric from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(METRIC_WEIGHTS.get(flag, 0) for flag in set(flags))


def unique_counter(items):
    """The counter references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


GAUGE_MIN = 100
GAUGE_MAX = 4400


def clamp_gauge(value):
    """Keep a gauge amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < GAUGE_MIN:
        return GAUGE_MIN
    if value > GAUGE_MAX:
        return GAUGE_MAX
    return value


def histogram_id(number):
    """Reference for a histogram: the prefix TX, a dash and the number padded with zeros to 7 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:07d}"
