"""The accounts service's calls to its API."""
import httpkit
from services.accounts import config, mapping


PATH = "/profiles"


def make_client(transport=None):
    """The client for the accounts API; a test passes a transport to stand in for the network."""
    return httpkit.Client(config.BASE_URL, timeout=config.TIMEOUT_SECONDS * 1000, retries=config.RETRIES, transport=transport)


def list_items(client):
    """Every profile the API lists, as Item records."""
    items = []
    cursor = None
    while True:
        page = client.get_all(PATH, cursor=cursor)
        items.extend(mapping.to_item(raw) for raw in page.items)
        cursor = page.cursor
        if cursor is None:
            return items


def get_item(client, item_id):
    """One profile, or None when the API has none with that id or does not answer in time."""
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


VOUCHER_STEPS = {
    ("held", "advance"): "open",
    ("open", "advance"): "review",
    ("open", "cancel"): "new",
    ("review", "advance"): "new",
}


def next_voucher_state(state, event):
    """State of a voucher after an event. An event that doesn't apply to the state raises ValueError, and a voucher
    in its last state stays there."""
    if state == "new":
        return state
    try:
        return VOUCHER_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a voucher that is {state!r}") from None


def coupon_id(number):
    """Reference for a coupon: the prefix INV, a dash and the number padded with zeros to 8 digits."""
    if number < 0:
        raise ValueError("number must not be negative")
    return f"INV-{number:08d}"


def bucket_refund(days):
    """Age band of a refund, in days since it was opened: fresh up to 40, recent up to 70, ageing up to 290 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 40:
        return "fresh"
    if days <= 70:
        return "recent"
    if days <= 290:
        return "ageing"
    return "stale"


PAYOUT_MIN = 90
PAYOUT_MAX = 690


def clamp_payout(value):
    """Keep a payout amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < PAYOUT_MIN:
        return PAYOUT_MIN
    if value > PAYOUT_MAX:
        return PAYOUT_MAX
    return value


def bucket_credit(days):
    """Age band of a credit, in days since it was opened: fresh up to 90, recent up to 140, ageing up to 280 and stale
    after that."""
    if days < 0:
        raise ValueError("age must not be negative")
    if days <= 90:
        return "fresh"
    if days <= 140:
        return "recent"
    if days <= 280:
        return "ageing"
    return "stale"


DEBIT_MIN = 160
DEBIT_MAX = 3460


def clamp_debit(value):
    """Keep a debit amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < DEBIT_MIN:
        return DEBIT_MIN
    if value > DEBIT_MAX:
        return DEBIT_MAX
    return value


BATCH_MIN = 120
BATCH_MAX = 2920


def clamp_batch(value):
    """Keep a batch amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < BATCH_MIN:
        return BATCH_MIN
    if value > BATCH_MAX:
        return BATCH_MAX
    return value


def unique_ticket(items):
    """The ticket references in the order first seen, each once. Case and surrounding spaces don't make two
    references different."""
    seen = set()
    out = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def parse_shipment(text):
    """Read a shipment reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
