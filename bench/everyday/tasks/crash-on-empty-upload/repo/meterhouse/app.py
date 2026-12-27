"""The application: finds the handler for a request and turns what it does into an answer."""
import logging
import re

from meterhouse import uploads, views
from meterhouse.errors import Refused
from meterhouse.web import Response

LOG = logging.getLogger("meterhouse")

ROUTES = [
    ("GET", "/sites", views.sites),
    ("GET", "/sites/{site}/tenants", views.tenants),
    ("GET", "/sites/{site}/readings", views.readings),
    ("GET", "/sites/{site}/tariffs", views.tariffs),
    ("GET", "/sites/{site}/imports", views.imports),
    ("GET", "/sites/{site}/documents", views.documents),
    ("GET", "/sites/{site}/documents/{document}", views.document),
    ("GET", "/sites/{site}/bills", views.bills),
    ("GET", "/sites/{site}/bills/{unit}", views.statement),
    ("POST", "/sites/{site}/{kind}", uploads.upload),
]


def _pattern(path):
    return re.compile(re.sub(r"{(\w+)}", r"(?P<\1>[^/]+)", path) + "/?")


class App:
    def __init__(self, store, clock):
        """`clock` is called without arguments and returns the local time as a datetime."""
        self.store = store
        self.clock = clock
        self.routes = [(method, _pattern(path), handler) for method, path, handler in ROUTES]

    def handle(self, request):
        try:
            handler, params = self._match(request)
            return handler(self, request, **params)
        except Refused as refusal:
            return Response(refusal.status, refusal.payload())
        except Exception:
            LOG.exception("%s %s failed", request.method, request.path)
            return Response(500, {"error": "internal", "message": "Something went wrong on our side.", "line": None})

    def _match(self, request):
        there = False
        for method, pattern, handler in self.routes:
            found = pattern.fullmatch(request.path)
            if found and method == request.method:
                return handler, found.groupdict()
            there = there or bool(found)
        if there:
            raise Refused("unknown_method", method=request.method)
        raise Refused("unknown_path")
