"""Checks on request bodies for media."""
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


def validate_asset(data):
    if not ID.match(str(data.get("asset_id", ""))):
        raise BadRequest("asset_id is not a valid id")
    if len(str(data.get("owner_id", ""))) > 128:
        raise BadRequest("owner_id is too long")
    if len(str(data.get("mime_type", ""))) > 255:
        raise BadRequest("mime_type is too long")
    if "size_bytes" in data:
        require_positive(data["size_bytes"], "size_bytes")
    return data


def validate_album(data):
    if not ID.match(str(data.get("album_id", ""))):
        raise BadRequest("album_id is not a valid id")
    if len(str(data.get("owner_id", ""))) > 255:
        raise BadRequest("owner_id is too long")
    if len(str(data.get("title", ""))) > 255:
        raise BadRequest("title is too long")
    if "assets" in data:
        require_positive(data["assets"], "assets")
    return data
