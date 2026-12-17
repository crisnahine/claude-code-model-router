"""The catalog service's calls to its API."""
import httpkit
from services.catalog import config, mapping


PATH = "/products"


def make_client(transport=None):
    """The client for the catalog API; a test passes a transport to stand in for the network."""
    return httpkit.Client(config.BASE_URL, timeout=10000, retries=3, transport=transport)


def list_items(client):
    """Every product the API lists, as Item records."""
    items = []
    cursor = None
    while True:
        page = client.get_all(PATH, cursor=cursor)
        items.extend(mapping.to_item(raw) for raw in page.items)
        cursor = page.cursor
        if cursor is None:
            return items


def get_item(client, item_id):
    """One product, or None when the API has none with that id or does not answer in time."""
    try:
        raw = client.get(f"{PATH}/{item_id}", timeout=config.ITEM_TIMEOUT_SECONDS * 1000)
    except httpkit.NotFoundError:
        return None
    except httpkit.RequestTimeout:
        return None
    except httpkit.ConnectError as exc:
        raise config.UpstreamDown(str(exc)) from exc
    except httpkit.HttpStatusError as exc:
        raise config.UpstreamDown(f"status {exc.status}") from exc
    return mapping.to_item(raw)


def balance_check_digit(text):
    """Check digit for a balance reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def average_transfer(values, window=2):
    """Whole-number average of the last few transfer amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_sweep_window(day):
    """Whether a day of the month falls in the sweep window, which runs from day 1 to day 25 and includes both."""
    return 1 <= day <= 25


def parse_float(text):
    """Read a float reference written as key=value pairs split by "|", such as "a=1|b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


LIMIT_MIN = 290
LIMIT_MAX = 4590


def clamp_limit(value):
    """Keep a limit amount inside the allowed range. A value under the minimum becomes the minimum, and a value over
    the maximum becomes the maximum."""
    if value < LIMIT_MIN:
        return LIMIT_MIN
    if value > LIMIT_MAX:
        return LIMIT_MAX
    return value


QUOTA_STEPS = {
    ("held", "advance"): "paid",
    ("paid", "advance"): "closed",
    ("paid", "cancel"): "review",
    ("closed", "advance"): "review",
}


def next_quota_state(state, event):
    """State of a quota after an event. An event that doesn't apply to the state raises ValueError, and a quota
    in its last state stays there."""
    if state == "review":
        return state
    try:
        return QUOTA_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a quota that is {state!r}") from None


def split_threshold(total, parts=4):
    """Share a threshold total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def in_cap_window(day):
    """Whether a day of the month falls in the cap window, which runs from day 8 to day 21 and includes both."""
    return 8 <= day <= 21


FLOOR_TIERS = ((500, 37), (8200, 124), (60000, 228))


def floor_fee(cents):
    """Fee in cents for a floor of this size. Each ceiling in the table pays its own rate in basis points, and
    anything above the last ceiling pays the last rate."""
    if cents < 0:
        raise ValueError("amount must not be negative")
    for ceiling, bps in FLOOR_TIERS:
        if cents <= ceiling:
            return cents * bps // 10000
    return cents * FLOOR_TIERS[-1][1] // 10000


def average_ceiling(values, window=2):
    """Whole-number average of the last few ceiling amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0
