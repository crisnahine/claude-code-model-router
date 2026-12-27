"""Signs small sets of facts that members carry around (docs/security.md)."""
import base64
import binascii
import hashlib
import hmac
import json

from alderwick import clock, config


class BadSignature(Exception):
    """Not signed by us, changed since, or run out."""


def _mac(body):
    return base64.urlsafe_b64encode(hmac.new(config.SIGNING_KEY.encode(), body.encode(), hashlib.sha256).digest())


def sign(facts, lifetime):
    """A text that holds the facts and is good for a timedelta. It has letters, digits, "-", "_", "=" and "." alone."""
    until = int((clock.now() + lifetime).timestamp())
    body = base64.urlsafe_b64encode(json.dumps({**facts, "exp": until}, sort_keys=True).encode()).decode()
    return f"{body}.{_mac(body).decode()}"


def read(text):
    """The facts of a text that we signed and that hasn't run out."""
    body, _, mac = text.partition(".")
    if not hmac.compare_digest(_mac(body), mac.encode()):
        raise BadSignature("not signed by us")
    try:
        facts = json.loads(base64.urlsafe_b64decode(body))
    except (binascii.Error, ValueError):
        raise BadSignature("not signed by us") from None
    if facts["exp"] <= clock.now().timestamp():
        raise BadSignature("it has run out")
    return facts
