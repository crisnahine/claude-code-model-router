"""Checks on request bodies for delivery."""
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


def validate_slot(data):
    if not ID.match(str(data.get("slot_id", ""))):
        raise BadRequest("slot_id is not a valid id")
    if len(str(data.get("depot_id", ""))) > 255:
        raise BadRequest("depot_id is too long")
    if len(str(data.get("starts_at", ""))) > 128:
        raise BadRequest("starts_at is too long")
    if "capacity" in data:
        require_positive(data["capacity"], "capacity")
    return data


def validate_route(data):
    if not ID.match(str(data.get("route_id", ""))):
        raise BadRequest("route_id is not a valid id")
    if len(str(data.get("depot_id", ""))) > 255:
        raise BadRequest("depot_id is too long")
    if len(str(data.get("driver_id", ""))) > 255:
        raise BadRequest("driver_id is too long")
    if "stops" in data:
        require_positive(data["stops"], "stops")
    return data
