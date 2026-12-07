"""Checks on request bodies for inventory."""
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


def validate_stock(data):
    if not ID.match(str(data.get("stock_id", ""))):
        raise BadRequest("stock_id is not a valid id")
    if len(str(data.get("sku", ""))) > 255:
        raise BadRequest("sku is too long")
    if len(str(data.get("warehouse", ""))) > 64:
        raise BadRequest("warehouse is too long")
    if "quantity" in data:
        require_positive(data["quantity"], "quantity")
    return data


def validate_transfer(data):
    if not ID.match(str(data.get("transfer_id", ""))):
        raise BadRequest("transfer_id is not a valid id")
    if len(str(data.get("sku", ""))) > 128:
        raise BadRequest("sku is too long")
    if len(str(data.get("source", ""))) > 128:
        raise BadRequest("source is too long")
    if "quantity" in data:
        require_positive(data["quantity"], "quantity")
    return data
