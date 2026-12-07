"""Checks on request bodies for recommendations."""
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


def validate_feed(data):
    if not ID.match(str(data.get("feed_id", ""))):
        raise BadRequest("feed_id is not a valid id")
    if len(str(data.get("customer_id", ""))) > 255:
        raise BadRequest("customer_id is too long")
    if "slot" in data:
        require_positive(data["slot"], "slot")
    if "size" in data:
        require_positive(data["size"], "size")
    return data


def validate_experiment(data):
    if not ID.match(str(data.get("experiment_id", ""))):
        raise BadRequest("experiment_id is not a valid id")
    if len(str(data.get("name", ""))) > 255:
        raise BadRequest("name is too long")
    if len(str(data.get("variant", ""))) > 255:
        raise BadRequest("variant is too long")
    if "traffic" in data:
        require_positive(data["traffic"], "traffic")
    return data
