"""One JSON line for each request (docs/operations.md)."""
import json
import logging

from alderwick import clock

log = logging.getLogger("alderwick.requests")

_HIDDEN = {"cookie", "x-csrf-token"}


def _headers(headers):
    return {name: "[hidden]" if name in _HIDDEN else value for name, value in sorted(headers.items())}


def write(request, pattern, status, milliseconds):
    """`pattern` is the route that answered, or None when there is none for the address."""
    log.info(
        json.dumps(
            {
                "at": clock.text(),
                "method": request.method,
                "route": pattern,
                "status": status,
                "ms": milliseconds,
                "member": request.member.id if request.member else None,
                "headers": _headers(request.headers),
            }
        )
    )
