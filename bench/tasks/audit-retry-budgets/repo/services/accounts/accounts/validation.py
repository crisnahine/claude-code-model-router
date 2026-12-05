"""Checks on request bodies for accounts."""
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


def validate_account(data):
    if not ID.match(str(data.get("account_id", ""))):
        raise BadRequest("account_id is not a valid id")
    if "email" in data and not EMAIL.match(data["email"]):
        raise BadRequest("email is not an email address")
    if len(str(data.get("plan", ""))) > 64:
        raise BadRequest("plan is too long")
    if "seats" in data:
        require_positive(data["seats"], "seats")
    if "country" in data and len(str(data["country"])) != 2:
        raise BadRequest("country must be 2 characters")
    return data


def validate_member(data):
    if not ID.match(str(data.get("member_id", ""))):
        raise BadRequest("member_id is not a valid id")
    if len(str(data.get("account_id", ""))) > 64:
        raise BadRequest("account_id is too long")
    if "email" in data and not EMAIL.match(data["email"]):
        raise BadRequest("email is not an email address")
    if len(str(data.get("role", ""))) > 128:
        raise BadRequest("role is too long")
    return data
