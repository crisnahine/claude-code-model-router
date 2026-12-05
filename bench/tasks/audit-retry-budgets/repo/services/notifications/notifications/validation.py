"""Checks on request bodies for notifications."""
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


def validate_message(data):
    if not ID.match(str(data.get("message_id", ""))):
        raise BadRequest("message_id is not a valid id")
    if "recipient" in data and not EMAIL.match(data["recipient"]):
        raise BadRequest("recipient is not an email address")
    if len(str(data.get("channel", ""))) > 255:
        raise BadRequest("channel is too long")
    if len(str(data.get("template", ""))) > 128:
        raise BadRequest("template is too long")
    return data


def validate_preference(data):
    if not ID.match(str(data.get("preference_id", ""))):
        raise BadRequest("preference_id is not a valid id")
    if len(str(data.get("customer_id", ""))) > 128:
        raise BadRequest("customer_id is too long")
    if len(str(data.get("channel", ""))) > 255:
        raise BadRequest("channel is too long")
    return data
