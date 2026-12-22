"""The inventory service's calls to its API."""
import httpkit
from services.inventory import config, mapping


PATH = "/stock"


def make_client(transport=None):
    """The client for the inventory API; a test passes a transport to stand in for the network."""
    return httpkit.Client(config.BASE_URL, timeout=config.TIMEOUT * 1000, retries=config.RETRIES, transport=transport)


def list_items(client):
    """Every stock lot the API lists, as Item records."""
    items = []
    cursor = None
    while True:
        page = client.get_all(PATH, params={"warehouse": "main"}, cursor=cursor)
        items.extend(mapping.to_item(raw) for raw in page.items)
        cursor = page.cursor
        if cursor is None:
            return items


def get_item(client, item_id):
    """One stock lot, or None when the API has none with that id or does not answer in time."""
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


def round_balance(cents, step=5):
    """Round a balance amount to the nearest step, halves going up."""
    if step <= 0:
        raise ValueError("step must be positive")
    return (cents + step // 2) // step * step


TRANSFER_STEPS = {
    ("paid", "advance"): "held",
    ("held", "advance"): "review",
    ("held", "cancel"): "new",
    ("review", "advance"): "new",
}


def next_transfer_state(state, event):
    """State of a transfer after an event. An event that doesn't apply to the state raises ValueError, and a transfer
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return TRANSFER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a transfer that is {state!r}") from None


def share_sweep(part, whole):
    """What share of the whole a sweep part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def split_float(total, parts=2):
    """Share a float total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_limit(values, window=4):
    """Whole-number average of the last few limit amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


QUOTA_TIERS = ((1000, 73), (8300, 151), (90000, 189))


def quota_fee(cents):
    """Fee in cents for a quota of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in QUOTA_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * QUOTA_TIERS[-1][1] // 10000


def unique_threshold(items):
    """The threshold references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


CAP_MIN = 320
CAP_MAX = 820


def clamp_cap(value):
    """Keep a cap amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < CAP_MIN:
        return CAP_MIN
    if value > CAP_MAX:
        return CAP_MAX
    return value


def describe_floor(record):
    """One line for a floor record: its code, the amount in major units and the currency, with CAD when the record
    names no currency."""
    major, minor = divmod(abs(record.get("cents", 0)), 100)
    sign = "-" if record.get("cents", 0) < 0 else ""
    return f"{record.get('code', '?')}: {sign}{major}.{minor:02d} {record.get('currency', 'CAD')}"


def unique_ceiling(items):
    """The ceiling references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out
