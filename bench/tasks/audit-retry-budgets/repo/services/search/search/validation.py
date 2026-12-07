"""Checks on request bodies for search."""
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


def validate_query(data):
    if not ID.match(str(data.get("query_id", ""))):
        raise BadRequest("query_id is not a valid id")
    if len(str(data.get("text", ""))) > 64:
        raise BadRequest("text is too long")
    if "locale" in data and len(str(data["locale"])) != 5:
        raise BadRequest("locale must be 5 characters")
    if "page" in data:
        require_positive(data["page"], "page")
    return data


def validate_synonym(data):
    if not ID.match(str(data.get("synonym_id", ""))):
        raise BadRequest("synonym_id is not a valid id")
    if len(str(data.get("term", ""))) > 128:
        raise BadRequest("term is too long")
    if "locale" in data and len(str(data["locale"])) != 5:
        raise BadRequest("locale must be 5 characters")
    if "weight" in data:
        require_positive(data["weight"], "weight")
    return data
