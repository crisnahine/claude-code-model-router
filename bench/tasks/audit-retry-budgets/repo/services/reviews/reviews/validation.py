"""Checks on request bodies for reviews."""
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


def validate_review(data):
    if not ID.match(str(data.get("review_id", ""))):
        raise BadRequest("review_id is not a valid id")
    if len(str(data.get("product_id", ""))) > 255:
        raise BadRequest("product_id is too long")
    if len(str(data.get("customer_id", ""))) > 128:
        raise BadRequest("customer_id is too long")
    if "rating" in data:
        require_positive(data["rating"], "rating")
    return data


def validate_report(data):
    if not ID.match(str(data.get("report_id", ""))):
        raise BadRequest("report_id is not a valid id")
    if len(str(data.get("review_id", ""))) > 64:
        raise BadRequest("review_id is too long")
    if len(str(data.get("reporter_id", ""))) > 128:
        raise BadRequest("reporter_id is too long")
    if len(str(data.get("reason", ""))) > 128:
        raise BadRequest("reason is too long")
    return data
