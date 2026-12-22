"""The billing service's calls to its API."""
import httpkit
from services.billing import config, mapping


PATH = "/invoices"


def make_client(transport=None):
    """The client for the billing API; a test passes a transport to stand in for the network."""
    return httpkit.Client(config.BASE_URL, timeout=config.TIMEOUT_SECONDS * 1000, retries=3, transport=transport)


def list_items(client):
    """Every invoice the API lists, as Item records."""
    items = []
    cursor = None
    while True:
        page = client.get_all(PATH, cursor=cursor)
        items.extend(mapping.to_item(raw) for raw in page.items)
        cursor = page.cursor
        if cursor is None:
            return items


def get_item(client, item_id):
    """One invoice, or None when the API has none with that id or does not answer in time."""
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


def average_cohort(values, window=2):
    """Whole-number average of the last few cohort amounts, as many as the window says; 0 when there are none."""
    recent = values[-window:] if window > 0 else []
    return sum(recent) // len(recent) if recent else 0


def in_campaign_window(day):
    """Whether a day of the month falls in the campaign window, which runs from day 3 to day 15 and includes both."""
    return 3 <= day <= 15


def split_template(total, parts=3):
    """Share a template total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def parse_draft(text):
    """Read a draft reference written as key=value pairs split by ";", such as "a=1;b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


def parse_review(text):
    """Read a review reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out


APPROVAL_STEPS = {
    ("open", "advance"): "review",
    ("review", "advance"): "paid",
    ("review", "cancel"): "void",
    ("paid", "advance"): "void",
}


def next_approval_state(state, event):
    """State of a approval after an event. An event that doesn't apply to the state raises ValueError, and a approval
    in its last state stays there."""
    if state == "void":
        return state
    try:
        return APPROVAL_STEPS[(state, event)]
    except KeyError:
        raise ValueError(f"{event!r} does not apply to a approval that is {state!r}") from None


def escalation_check_digit(text):
    """Check digit for a escalation reference: the digits are weighted from the right by 1, 2, 3 and so on, summed and
    taken modulo 3. Anything that is not a digit is ignored."""
    digits = [int(c) for c in text if c.isdigit()]
    total = sum(d * (i + 1) for i, d in enumerate(reversed(digits)))
    return total % 3


def split_handoff(total, parts=5):
    """Share a handoff total over equal parts in whole cents. The first parts take the leftover cents, one each."""
    if parts < 1:
        raise ValueError("parts must be at least one")
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]


def parse_queue(text):
    """Read a queue reference written as key=value pairs split by ",", such as "a=1,b=2". A pair with no
    value is left out, and a value that is a whole number is returned as one."""
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not value:
            continue
        out[key] = int(value) if value.lstrip("-").isdigit() else value
    return out
