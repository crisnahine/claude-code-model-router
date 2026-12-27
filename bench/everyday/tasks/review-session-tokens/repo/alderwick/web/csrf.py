"""Writes that come with the cookie prove that our own app sent them (docs/security.md)."""
import hmac

from alderwick.errors import Forbidden

_READS = ("GET", "HEAD")


def check(request):
    if request.method in _READS or request.session is None:
        return
    given = request.headers.get("x-csrf-token", "")
    if not hmac.compare_digest(given.encode(), request.session.csrf.encode()):
        raise Forbidden("the CSRF token is missing or wrong")
