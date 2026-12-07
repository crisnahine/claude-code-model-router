"""Checks on request bodies for documents."""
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


def validate_document(data):
    if not ID.match(str(data.get("document_id", ""))):
        raise BadRequest("document_id is not a valid id")
    if len(str(data.get("account_id", ""))) > 255:
        raise BadRequest("account_id is too long")
    if len(str(data.get("kind", ""))) > 64:
        raise BadRequest("kind is too long")
    if "size_bytes" in data:
        require_positive(data["size_bytes"], "size_bytes")
    return data


def validate_template(data):
    if not ID.match(str(data.get("template_id", ""))):
        raise BadRequest("template_id is not a valid id")
    if len(str(data.get("name", ""))) > 128:
        raise BadRequest("name is too long")
    if "locale" in data and len(str(data["locale"])) != 5:
        raise BadRequest("locale must be 5 characters")
    if "version" in data:
        require_positive(data["version"], "version")
    return data
