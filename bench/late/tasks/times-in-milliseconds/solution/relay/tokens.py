"""Tokens for the customers' own programs, which check them with whatever JWT library they have (RFC 7519)."""
import base64
import hashlib
import hmac
import json

from . import clock

LEEWAY = 30_000


def _part(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _sign(text, key):
    return _part(hmac.new(key, text.encode(), hashlib.sha256).digest())


def issue(subject, key, life):
    now = clock.now() // 1000  # RFC 7519 has seconds
    claims = {"sub": subject, "iat": now, "exp": now + int(life) // 1000}
    text = _part(b'{"alg":"HS256","typ":"JWT"}') + "." + _part(json.dumps(claims).encode())
    return text + "." + _sign(text, key)


def check(token, key):
    """The subject and how long the token is still good for, or None. Also takes tokens of the customers' own."""
    text, _, sign = token.rpartition(".")
    if not hmac.compare_digest(sign, _sign(text, key)):
        return None
    body = text.split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    left = clock.from_seconds(claims["exp"]) - clock.now()
    return (claims["sub"], max(left, 0)) if left > -LEEWAY else None
