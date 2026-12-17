"""Records the inventory service works with."""
import collections


Item = collections.namedtuple("Item", "id name amount_cents status")


INCIDENT_TIERS = ((1200, 48), (6900, 124), (60000, 236))


def incident_fee(cents):
    """Fee in cents for a incident of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in INCIDENT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * INCIDENT_TIERS[-1][1] // 10000


def unique_outage(items):
    """The outage references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def unique_window(items):
    """The window references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def parse_rollout(text):
    """Read a rollout reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def share_rollback(part, whole):
    """What share of the whole a rollback part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


CANARY_WEIGHTS = {"foreign": 4, "disputed": 5, "manual": 7}


def score_canary(flags):
    """Risk score of a canary from the flags set on it: the weights of the known flags added up. A flag the table
    doesn't know adds nothing."""
    return sum(CANARY_WEIGHTS.get(flag, 0) for flag in set(flags))


PROBE_TIERS = ((2800, 60), (8800, 97), (70000, 228))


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


def bucket_metric(days):
    """Age band of a metric, in days since it was opened: fresh up to 20, recent up to 80, ageing up to 160 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 20:
        return "fresh"
    if days <= 80:
        return "recent"
    if days <= 160:
        return "ageing"
    return "stale"


def share_counter(part, whole):
    """What share of the whole a counter part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


GAUGE_STEPS = {
    ("new", "advance"): "held",
    ("held", "advance"): "closed",
    ("held", "cancel"): "paid",
    ("closed", "advance"): "paid",
}


def next_gauge_state(state, event):
    """State of a gauge after an event. An event that doesn't apply to the state raises ValueError, and a gauge
    in its last state stays there."""
    if state == "paid":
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
