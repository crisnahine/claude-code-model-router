"""Checks on request bodies for shipping."""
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


def validate_shipment(data):
    if not ID.match(str(data.get("shipment_id", ""))):
        raise BadRequest("shipment_id is not a valid id")
    if len(str(data.get("order_id", ""))) > 128:
        raise BadRequest("order_id is too long")
    if len(str(data.get("carrier", ""))) > 64:
        raise BadRequest("carrier is too long")
    if "weight_g" in data:
        require_positive(data["weight_g"], "weight_g")
    return data


def validate_label(data):
    if not ID.match(str(data.get("label_id", ""))):
        raise BadRequest("label_id is not a valid id")
    if len(str(data.get("shipment_id", ""))) > 128:
        raise BadRequest("shipment_id is too long")
    if len(str(data.get("carrier", ""))) > 128:
        raise BadRequest("carrier is too long")
    if len(str(data.get("format", ""))) > 64:
        raise BadRequest("format is too long")
    return data
