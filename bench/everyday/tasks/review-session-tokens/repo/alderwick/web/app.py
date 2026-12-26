"""Takes a request through the checks to its handler."""
import logging
import time

from alderwick.errors import Forbidden, NotFound, Refused
from alderwick.web import csrf, identity, request_log, routing
from alderwick.web.handlers import account, bookings, members, rooms, session  # noqa: F401
from alderwick.web.http import Response
from alderwick.web.ratelimit import RateLimit

log = logging.getLogger(__name__)


class App:
    def __init__(self, conn, limit=None):
        self.conn, self.limit = conn, limit or RateLimit()

    def handle(self, request):
        started = time.monotonic()
        found = routing.find(request.method, request.path)
        try:
            response = self._answer(request, found)
        except Refused as error:
            response = Response(error.status, {"error": str(error)})
        except Exception:
            log.exception("%s %s", request.method, found[0] if found else "?")
            response = Response(500, {"error": "that went wrong, and it is our fault"})
        milliseconds = round(1000 * (time.monotonic() - started))
        request_log.write(request, found[0] if found else None, response.status, milliseconds)
        return response

    def _answer(self, request, found):
        if found is None:
            self.limit.check(request)
            raise NotFound("there is nothing here")
        _, access, handler, args = found
        try:
            if access != routing.OPEN:
                identity.identify(self.conn, request)
        finally:
            self.limit.check(request)  # also when nobody is signed in, by address
        csrf.check(request)
        if access == routing.MANAGER and not request.member.is_manager:
            raise Forbidden("for managers only")
        return handler(self, request, *args)
