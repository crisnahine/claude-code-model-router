"""Finds the route of a request, checks the role and turns errors into answers."""
import re

from stallbook.errors import AppError, NotFound
from stallbook.http import auth, routes_bookings, routes_invoices, routes_markets, routes_traders, routes_webhooks
from stallbook.http.messages import Answer

MODULES = (routes_markets, routes_traders, routes_bookings, routes_invoices, routes_webhooks)


class Context:
    """What a route gets: the app, the request, the parts of the path and the name of the caller."""

    def __init__(self, app, request, parts, actor):
        self.app = app
        self.request = request
        self.parts = parts
        self.actor = actor

    def __getitem__(self, name):
        return self.parts[name]


def _pattern(path):
    return re.compile("^" + re.sub(r"\{([a-z_]+)\}", r"(?P<\1>[^/]+)", path) + "$")


class Router:
    def __init__(self, app):
        self.app = app
        self.routes = []

    def add(self, method, path, role, handler):
        """`handler` takes a Context and returns (status, data)."""
        self.routes.append((method, _pattern(path), role, handler))

    def handle(self, request):
        try:
            name, role = auth.caller(request, self.app.config.tokens)
            handler, needed, parts = self._find(request)
            auth.check_role(role, needed)
            status, data = handler(Context(self.app, request, parts, name))
            return Answer(status, data)
        except AppError as why:
            return Answer(why.status, {"error": {"code": why.code, "message": why.message}})

    def _find(self, request):
        for method, pattern, role, handler in self.routes:
            match = pattern.match(request.path)
            if match and method == request.method:
                return handler, role, match.groupdict()
        raise NotFound(f"nothing answers {request.method} {request.path}")


def build_router(app):
    router = Router(app)
    for module in MODULES:
        module.add_routes(router)
    return router
