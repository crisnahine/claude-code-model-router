"""Finds out who is calling, from a session token or an API key."""
import hashlib

from hire.callers import ANONYMOUS, Caller
from hire.http import Unauthorized


def digest(secret):
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def run(request):
    header = request.headers.get("authorization", "")
    kind, _, secret = header.partition(" ")
    if not header:
        request.caller = ANONYMOUS
    elif kind == "Bearer":
        request.caller = from_session(request, secret)
    elif kind == "Key":
        request.caller = from_key(request, secret)
    else:
        raise Unauthorized("use a Bearer token or an API key")


def from_session(request, token):
    session = request.store.sessions.first(token=digest(token))
    if session is None or session["expires_at"] <= request.store.now():
        raise Unauthorized("the session is over")
    user = request.store.users.get(session["user_id"])
    if user is None or not user["active"]:
        raise Unauthorized("the account is closed")
    return Caller(user["role"], user["id"], user.get("customer_id"), user.get("depot_id"), user["name"])


def from_key(request, secret):
    key = request.store.keys.first(secret=digest(secret))
    if key is None or key["revoked"]:
        raise Unauthorized("unknown API key")
    return Caller("service", key["id"], name=key["name"])
