"""Checks on request bodies for payments."""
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


def validate_payment(data):
    if not ID.match(str(data.get("payment_id", ""))):
        raise BadRequest("payment_id is not a valid id")
    if len(str(data.get("order_id", ""))) > 128:
        raise BadRequest("order_id is too long")
    if "amount_cents" in data:
        require_positive(data["amount_cents"], "amount_cents")
    if "currency" in data and len(str(data["currency"])) != 3:
        raise BadRequest("currency must be 3 characters")
    return data


def validate_payout(data):
    if not ID.match(str(data.get("payout_id", ""))):
        raise BadRequest("payout_id is not a valid id")
    if len(str(data.get("merchant_id", ""))) > 64:
        raise BadRequest("merchant_id is too long")
    if "amount_cents" in data:
        require_positive(data["amount_cents"], "amount_cents")
    if "currency" in data and len(str(data["currency"])) != 3:
        raise BadRequest("currency must be 3 characters")
    return data
