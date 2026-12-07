"""Checks on request bodies for tax."""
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


def validate_rate(data):
    if not ID.match(str(data.get("rate_id", ""))):
        raise BadRequest("rate_id is not a valid id")
    if "country" in data and len(str(data["country"])) != 2:
        raise BadRequest("country must be 2 characters")
    if len(str(data.get("region", ""))) > 255:
        raise BadRequest("region is too long")
    if "percent" in data:
        require_positive(data["percent"], "percent")
    return data


def validate_filing(data):
    if not ID.match(str(data.get("filing_id", ""))):
        raise BadRequest("filing_id is not a valid id")
    if "country" in data and len(str(data["country"])) != 2:
        raise BadRequest("country must be 2 characters")
    if len(str(data.get("period", ""))) > 64:
        raise BadRequest("period is too long")
    if "total_cents" in data:
        require_positive(data["total_cents"], "total_cents")
    return data
