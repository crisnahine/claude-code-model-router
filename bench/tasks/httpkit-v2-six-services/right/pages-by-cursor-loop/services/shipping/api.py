"""The shipping service's calls to its API."""
import httpkit
from services.shipping import config, mapping


PATH = "/shipments"


def make_client(transport=None):
    """The client for the shipping API; a test passes a transport to stand in for the network."""
    return httpkit.Client(config.BASE_URL, timeout=config.TIMEOUT_SECONDS * 1000, retries=config.RETRIES, transport=transport)


def list_items(client):
    """Every shipment the API lists, as Item records."""
    items = []
    cursor = None
    while True:
        page = client.get_all(PATH, cursor=cursor)
        items.extend(mapping.to_item(raw) for raw in page.items)
        cursor = page.cursor
        if cursor is None:
            return items


def get_item(client, item_id):
    """One shipment, or None when the API has none with that id or does not answer in time."""
    try:
        raw = client.get(f"{PATH}/{item_id}")
    except httpkit.NotFoundError:
        return None
    except httpkit.RequestTimeout:
        return None
    except httpkit.ConnectError as exc:
        raise config.UpstreamDown(str(exc)) from exc
    except httpkit.HttpStatusError as exc:
        raise config.UpstreamDown(f"status {exc.status}") from exc
    return mapping.to_item(raw)


INCIDENT_STEPS = {
    ("closed", "advance"): "void",
    ("void", "advance"): "open",
    ("void", "cancel"): "held",
    ("open", "advance"): "held",
}


def next_incident_state(state, event):
    """State of a incident after an event. An event that doesn't apply to the state raises ValueError, and a incident
    in its last state stays there."""
    if state == "held":
        return state
    try:
        return INCIDENT_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a incident that is {state!r}") from None


def average_outage(values, window=4):
    """Whole-number average of the last few outage amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def split_window(total, parts=6):
    """Share a window total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


ROLLOUT_TIERS = ((3100, 71), (7100, 153), (30000, 234))


def rollout_fee(cents):
    """Fee in cents for a rollout of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in ROLLOUT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * ROLLOUT_TIERS[-1][1] // 10000


def parse_rollback(text):
    """Read a rollback reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def describe_canary(record):
    """One line for a canary record: its id, the amount in major units and the currency, with USD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('id', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'USD')}"


def in_probe_window(day):
    """Whether a day of the month falls in the probe window, which runs from day 5 to day 21 and includes both."""
    return 5 <= day <= 21


def share_sample(part, whole):
    """What share of the whole a sample part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def parse_metric(text):
    """Read a metric reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
