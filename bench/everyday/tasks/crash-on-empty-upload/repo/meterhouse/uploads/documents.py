"""Contracts, meter photos and other papers of a site. They are kept as they come."""
import re

from meterhouse.errors import Refused
from meterhouse.uploads import body

TYPES = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}


def take(store, site, request, now):
    kind = body.media_type(request, tuple(TYPES))
    if not request.body:
        raise Refused("empty_file")
    number = store.add_document(
        site, _name(request.header("X-File-Name"), kind, now), kind, now.isoformat(timespec="seconds"), request.body)
    return {"rows": 1, "document": number}


def _name(given, kind, now):
    """The name that the sender gave the file, without a path and without characters that a file name can't have."""
    name = re.sub(r'[\x00-\x1f<>:"|?*]', "", given.replace("\\", "/").rsplit("/", 1)[-1]).strip(" .")
    return name[:120] or now.strftime("document-%Y%m%d-%H%M%S") + TYPES[kind]
