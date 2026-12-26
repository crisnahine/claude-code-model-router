"""What a request to an endpoint looks like: its body and its signature (docs/webhooks.md, section 2)."""
import base64
import hashlib
import hmac

from stallbook import jsonio
from stallbook.webhooks.endpoints import SECRET_PREFIX

USER_AGENT = "Stallbook-Webhooks/1"


def without_internal(value):
    """The value without the fields whose name begins with an underscore, at any depth."""
    if isinstance(value, dict):
        return {name: without_internal(inner) for name, inner in value.items() if not name.startswith("_")}
    if isinstance(value, list):
        return [without_internal(inner) for inner in value]
    return value


def body_of(event):
    return jsonio.canonical({"id": event.id, "type": event.type, "occurred_at": event.occurred_at,
                             "subject": event.subject, "data": without_internal(event.data)})


def _sign(secret, message):
    key = base64.b64decode(secret[len(SECRET_PREFIX):])
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def signature(endpoint, delivery_id, body, seconds, now_text):
    """The signature header. During the change of a secret it has two signatures, the current secret's first."""
    good = [endpoint["secret"]]
    if endpoint["previous_secret"] and now_text < endpoint["previous_secret_expires_at"]:
        good.append(endpoint["previous_secret"])
    message = f"{seconds}.{delivery_id}.".encode("ascii") + body
    return ",".join([f"t={seconds}"] + [f"v1={_sign(secret, message)}" for secret in good])


def headers(delivery, endpoint, seconds, now_text):
    return {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "Stallbook-Delivery": delivery["id"],
        "Stallbook-Event": delivery["event_type"],
        "Stallbook-Attempt": str(delivery["attempts"] + 1),
        "Stallbook-Signature": signature(endpoint, delivery["id"], delivery["body"], seconds, now_text),
    }
