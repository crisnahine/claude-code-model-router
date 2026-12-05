"""Checks on request bodies for catalog."""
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


def validate_product(data):
    if not ID.match(str(data.get("product_id", ""))):
        raise BadRequest("product_id is not a valid id")
    if len(str(data.get("sku", ""))) > 255:
        raise BadRequest("sku is too long")
    if len(str(data.get("title", ""))) > 64:
        raise BadRequest("title is too long")
    if len(str(data.get("category", ""))) > 255:
        raise BadRequest("category is too long")
    return data


def validate_variant(data):
    if not ID.match(str(data.get("variant_id", ""))):
        raise BadRequest("variant_id is not a valid id")
    if len(str(data.get("product_id", ""))) > 64:
        raise BadRequest("product_id is too long")
    if len(str(data.get("sku", ""))) > 64:
        raise BadRequest("sku is too long")
    if len(str(data.get("color", ""))) > 255:
        raise BadRequest("color is too long")
    return data
