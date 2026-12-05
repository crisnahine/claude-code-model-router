"""Checks on request bodies for coupons."""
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


def validate_coupon(data):
    if not ID.match(str(data.get("coupon_id", ""))):
        raise BadRequest("coupon_id is not a valid id")
    if len(str(data.get("code", ""))) > 128:
        raise BadRequest("code is too long")
    if "percent_off" in data:
        require_positive(data["percent_off"], "percent_off")
    if "max_uses" in data:
        require_positive(data["max_uses"], "max_uses")
    return data


def validate_redemption(data):
    if not ID.match(str(data.get("redemption_id", ""))):
        raise BadRequest("redemption_id is not a valid id")
    if len(str(data.get("coupon_id", ""))) > 128:
        raise BadRequest("coupon_id is too long")
    if len(str(data.get("order_id", ""))) > 128:
        raise BadRequest("order_id is too long")
    if len(str(data.get("customer_id", ""))) > 64:
        raise BadRequest("customer_id is too long")
    return data
