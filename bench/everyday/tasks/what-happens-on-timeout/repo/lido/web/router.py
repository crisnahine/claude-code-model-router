"""Requests, answers, and which handler takes which request."""
import re
from dataclasses import dataclass, field

from lido.errors import NotFound

ROUTES = []


@dataclass
class Route:
    method: str
    path: str
    handler: object
    errors: dict = field(default_factory=dict)
    pattern: object = None


@dataclass
class Request:
    method: str
    path: str
    body: dict = field(default_factory=dict)
    customer: int = 0
    language: str = "en"


@dataclass
class Response:
    status: int
    key: str
    data: dict = field(default_factory=dict)
    headers: dict = field(default_factory=dict)
    text: str = ""

    def body(self) -> dict:
        return {"message": {"key": self.key, "text": self.text}, "data": self.data}


def ok(key: str, **data) -> Response:
    return Response(200, key, data)


def created(key: str, **data) -> Response:
    return Response(201, key, data)


def accepted(key: str, **data) -> Response:
    """We have the request, and the outcome comes later."""
    return Response(202, key, data)


def route(method: str, path: str, errors: dict = None):
    """Register a handler. `errors` has the classes for which this route tells the client something of its own, each with a
    status and a message key. See lido/web/errors.py for how it is read."""
    pattern = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>\\d+)", path) + "$")

    def register(handler):
        ROUTES.append(Route(method, path, handler, errors or {}, pattern))
        return handler
    return register


def match(method: str, path: str):
    """The route for a request and the ids in its path, or NotFound."""
    from lido import routes  # noqa: F401  (registers them all)
    for candidate in ROUTES:
        found = candidate.pattern.match(path)
        if found and candidate.method == method:
            return candidate, {name: int(value) for name, value in found.groupdict().items()}
    raise NotFound(f"{method} {path}")
