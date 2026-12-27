"""From a method and a path to a route."""
import re
from dataclasses import dataclass
from typing import Callable, FrozenSet, Optional, Pattern

from lanebook.errors import ApiError


@dataclass(frozen=True)
class Route:
    method: str
    pattern: Pattern
    handler: Callable
    allowed: Optional[FrozenSet[str]]  # None lets everybody in, with a token or without

    def check(self, who):
        if self.allowed is None:
            return
        if who is None:
            raise ApiError("no_token", "this needs a token")
        if who not in self.allowed:
            raise ApiError("not_allowed", f"the {who} may not do this")


class Router:
    def __init__(self):
        self.routes = []

    def add(self, method, path, handler, allowed=None):
        """`path` has names in braces, such as /pools/{pool}. The handler gets them as arguments."""
        pattern = re.compile(re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path))
        self.routes.append(Route(method, pattern, handler, None if allowed is None else frozenset(allowed)))

    def find(self, method, path):
        """The route and the values in its path."""
        elsewhere = False
        for route in self.routes:
            match = route.pattern.fullmatch(path)
            if match and route.method == method:
                return route, match.groupdict()
            elsewhere = elsewhere or match is not None
        if elsewhere:
            raise ApiError("method_not_allowed", f"{path} has no {method}")
        raise ApiError("not_found", f"there is nothing at {path}")
