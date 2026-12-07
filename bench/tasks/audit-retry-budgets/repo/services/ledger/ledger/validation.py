"""Checks on request bodies for ledger."""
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


def validate_entry(data):
    if not ID.match(str(data.get("entry_id", ""))):
        raise BadRequest("entry_id is not a valid id")
    if len(str(data.get("account_id", ""))) > 255:
        raise BadRequest("account_id is too long")
    if "amount_cents" in data:
        require_positive(data["amount_cents"], "amount_cents")
    if "currency" in data and len(str(data["currency"])) != 3:
        raise BadRequest("currency must be 3 characters")
    return data


def validate_period(data):
    if not ID.match(str(data.get("period_id", ""))):
        raise BadRequest("period_id is not a valid id")
    if len(str(data.get("month", ""))) > 255:
        raise BadRequest("month is too long")
    if len(str(data.get("closed_by", ""))) > 64:
        raise BadRequest("closed_by is too long")
    if "entries" in data:
        require_positive(data["entries"], "entries")
    return data
