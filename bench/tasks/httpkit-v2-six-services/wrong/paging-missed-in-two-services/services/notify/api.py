"""The notify service's calls to its API."""
import httpkit
from services.notify import config, mapping


PATH = "/messages"


def make_client(transport=None):
    """The client for the notify API; a test passes a transport to stand in for the network."""
    return httpkit.Client(config.BASE_URL, retries=3, transport=transport)


def list_items(client):
    """Every message the API lists, as Item records."""
    return [mapping.to_item(raw) for raw in client.get_all(PATH, params={"status": "queued"})]


def get_item(client, item_id):
    """One message, or None when the API has none with that id or does not answer in time."""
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


QUOTA_STEPS = {
    ("paid", "advance"): "held",
    ("held", "advance"): "review",
    ("held", "cancel"): "open",
    ("review", "advance"): "open",
}


def next_quota_state(state, event):
    """State of a quota after an event. An event that doesn't apply to the state raises ValueError, and a quota
    in its last state stays there."""
    if state == "open":
        return state
    try:
        return QUOTA_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a quota that is {state!r}") from None


def share_threshold(part, whole):
    """What share of the whole a threshold part is, in basis points rounded down; 0 for an empty whole."""
    if whole <= 0:
        return 0
    return part * 10000 // whole


def cap_id(number):
    """Reference for a cap: the prefix TX, a dash and the number padded with zeros to 5 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"TX-{number:05d}"


def split_floor(total, parts=6):
    """Share a floor total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def average_ceiling(values, window=4):
    """Whole-number average of the last few ceiling amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def average_margin(values, window=4):
    """Whole-number average of the last few margin amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def parse_spread(text):
    """Read a spread reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


DISCOUNT_TIERS = ((1300, 29), (8000, 99), (30000, 190))


def discount_fee(cents):
    """Fee in cents for a discount of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in DISCOUNT_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * DISCOUNT_TIERS[-1][1] // 10000


def parse_markup(text):
    """Read a markup reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def levy_id(number):
    """Reference for a levy: the prefix PO, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"PO-{number:08d}"
