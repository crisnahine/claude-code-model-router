"""The door for partners: schools, clubs and travel agencies that send photos for their customers.

A partner signs each request with a key of its own, HMAC-SHA256 over the method, the path and the body.
"""
import hashlib
import hmac
import json
import sys
from pathlib import Path

from common import settings as config
from common import web
from common.queue import Queue
from common.store import Store
from services.intake import checks

KEYS = Path("/run/secrets/partner_keys")

api = web.Api()
settings = config.load()


@api.on("PUT", r"/v2/(?P<partner>[a-z0-9-]+)/customers/(?P<customer>c\d+)/photos/(?P<name>[\w.-]{1,120})")
def deliver(environ, partner, customer, name):
    content = web.body_of(environ)
    _check_signature(environ, partner, content)
    kind = checks.inspect(content, settings)
    photo = Store(settings).add(customer, name, kind, content, source=f"partner:{partner}")
    Queue(settings, "proofs").put(photo=photo, album=partner)
    return 201, {"photo": photo}


@api.on("GET", r"/v2/(?P<partner>[a-z0-9-]+)/limits")
def limits_of(environ, partner):
    """What we take from partners, so their programs needn't guess."""
    _check_signature(environ, partner, b"")
    return 200, {"max_mb": settings.get("uploads.max_mb"), "types": settings.get("uploads.types"),
                 "smallest_px": settings.get("uploads.smallest_px")}


def _check_signature(environ, partner: str, content: bytes) -> None:
    key = json.loads(KEYS.read_text(encoding="utf-8")).get(partner, "")
    text = f"{environ['REQUEST_METHOD']}\n{environ['PATH_INFO']}\n".encode("utf-8") + content
    wanted = hmac.new(key.encode("utf-8"), text, hashlib.sha256).hexdigest()
    if not key or not hmac.compare_digest(wanted, environ.get("HTTP_X_SIGNATURE", "")):
        raise web.Refused(403, "bad_signature", "The signature doesn't fit the request.")


if __name__ == "__main__":
    web.serve(api, int(sys.argv[1]))
