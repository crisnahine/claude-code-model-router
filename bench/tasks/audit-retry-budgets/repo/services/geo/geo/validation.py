"""Checks on request bodies for geo."""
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


def validate_place(data):
    if not ID.match(str(data.get("place_id", ""))):
        raise BadRequest("place_id is not a valid id")
    if len(str(data.get("name", ""))) > 64:
        raise BadRequest("name is too long")
    if "country" in data and len(str(data["country"])) != 2:
        raise BadRequest("country must be 2 characters")
    if len(str(data.get("postcode", ""))) > 64:
        raise BadRequest("postcode is too long")
    return data


def validate_zone(data):
    if not ID.match(str(data.get("zone_id", ""))):
        raise BadRequest("zone_id is not a valid id")
    if len(str(data.get("name", ""))) > 64:
        raise BadRequest("name is too long")
    if "country" in data and len(str(data["country"])) != 2:
        raise BadRequest("country must be 2 characters")
    if "radius_m" in data:
        require_positive(data["radius_m"], "radius_m")
    return data
