"""Groups of routes, and the router that finds the route for a request."""
import re

from hire.http import MethodNotAllowed, NotFound

PLACEHOLDER = re.compile(r"\{(\w+)\}")


class Route:
    """`default` is the rule of the group, for handlers that carry none. `override` comes from config/access*.json."""

    def __init__(self, method, path, handler, default):
        self.method = method
        self.path = path
        self.handler = handler
        self.default = default
        self.override = None
        self.pattern = re.compile("^" + PLACEHOLDER.sub(r"(?P<\1>[^/]+)", path) + "$")

    @property
    def key(self):
        return f"{self.method} {self.path}"

    def __repr__(self):
        return f"<Route {self.key} -> {self.handler.__name__}>"


class Group:
    """Routes that share a prefix and a default rule. Its methods are decorators that register a handler:

        bookings = Group("/v1/bookings", default=permission("bookings.read"))

        @bookings.get("/{booking_id}")
        def show_booking(request, booking_id): ...
    """

    def __init__(self, prefix, default):
        self.prefix = prefix
        self.default = default
        self.routes = []

    def _register(self, method, path):
        def register(handler):
            self.routes.append(Route(method, self.prefix + path, handler, self.default))
            return handler
        return register

    def get(self, path=""):
        return self._register("GET", path)

    def post(self, path=""):
        return self._register("POST", path)

    def put(self, path=""):
        return self._register("PUT", path)

    def patch(self, path=""):
        return self._register("PATCH", path)

    def delete(self, path=""):
        return self._register("DELETE", path)


class Router:
    def __init__(self, groups):
        self.routes = [route for group in groups for route in group.routes]
        seen = set()
        for route in self.routes:
            if route.key in seen:
                raise ValueError(f"{route.key} is registered twice")
            seen.add(route.key)

    def find(self, method, path):
        """The first route that fits, with the values of its placeholders."""
        other_method = False
        for route in self.routes:
            match = route.pattern.match(path)
            if match and route.method == method:
                return route, match.groupdict()
            other_method = other_method or bool(match)
        if other_method:
            raise MethodNotAllowed(f"{method} isn't supported here")
        raise NotFound("no such route")
