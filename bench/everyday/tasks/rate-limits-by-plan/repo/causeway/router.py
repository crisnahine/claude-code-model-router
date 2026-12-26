"""Finds the route of a request."""
import re

from causeway.errors import GatewayError


def pattern(path):
    """'/v1/styles/{style}' as a regular expression. A parameter is one part of the path."""
    parts = re.split(r"\{(\w+)\}", path)
    text = "".join(re.escape(part) if n % 2 == 0 else f"(?P<{part}>[^/]+)" for n, part in enumerate(parts))
    return re.compile(text)


class Router:
    def __init__(self, routes):
        # A path without parameters goes before one with them: /v1/tiles/x/metadata is no tile
        self.routes = sorted(((pattern(r.path), r) for r in routes), key=lambda pair: pair[1].path.count("{"))

    def methods(self, path):
        return sorted({route.method for regex, route in self.routes if regex.fullmatch(path)})

    def match(self, method, path):
        for regex, route in self.routes:
            if route.method == method and regex.fullmatch(path):
                return route
        allowed = self.methods(path)
        if allowed:
            raise GatewayError(405, "method_not_allowed", f"{method} isn't possible here.", {"Allow": ", ".join(allowed)})
        raise GatewayError(404, "route_unknown", f"There is nothing at {path}.")
