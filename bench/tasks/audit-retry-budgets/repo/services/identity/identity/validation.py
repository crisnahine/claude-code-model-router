"""Checks on request bodies for identity."""
import re

from service_base import BadRequest

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$")
ID = re.compile(r"^[a-z0-9][a-z0-9_-]{2,63}$")


def require_fields(data, names):
    if not isinstance(data, dict):
        raise BadRequest("the body must be a JSON object")
    missing = [n for n in names if data.get(n) in (None, "")]
    if missing:
        raise BadRequest("missing: " + ", ".join(missing))
    return data


def require_positive(value, name):
    if not isinstance(value, int) or value <= 0:
        raise BadRequest(f"{name} must be a positive whole number")
    return value


def require_one_of(value, allowed, name):
    if value not in allowed:
        raise BadRequest(f"{name} must be one of {', '.join(sorted(allowed))}")
    return value


def validate_login(data):
    if not ID.match(str(data.get("login_id", ""))):
        raise BadRequest("login_id is not a valid id")
    if len(str(data.get("user_id", ""))) > 64:
        raise BadRequest("user_id is too long")
    if len(str(data.get("method", ""))) > 128:
        raise BadRequest("method is too long")
    if len(str(data.get("ip", ""))) > 255:
        raise BadRequest("ip is too long")
    return data


def validate_token(data):
    if not ID.match(str(data.get("token_id", ""))):
        raise BadRequest("token_id is not a valid id")
    if len(str(data.get("user_id", ""))) > 128:
        raise BadRequest("user_id is too long")
    if len(str(data.get("scope", ""))) > 255:
        raise BadRequest("scope is too long")
    if len(str(data.get("expires_at", ""))) > 255:
        raise BadRequest("expires_at is too long")
    return data
