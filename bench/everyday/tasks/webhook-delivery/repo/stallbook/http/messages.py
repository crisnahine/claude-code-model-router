"""A request and an answer, apart from any server, so that tests and the server use the same."""
from dataclasses import dataclass, field
from typing import Dict

from stallbook import jsonio
from stallbook.errors import BadRequest


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    body: bytes = b""

    def header(self, name):
        for key, value in self.headers.items():
            if key.lower() == name.lower():
                return value
        return None

    def json(self):
        """The body as a JSON object. No body is an empty object."""
        if not self.body.strip():
            return {}
        try:
            value = jsonio.loads(self.body)
        except (ValueError, RecursionError):
            raise BadRequest("the body isn't valid JSON") from None
        if not isinstance(value, dict):
            raise BadRequest("the body must be a JSON object")
        return value


@dataclass(frozen=True)
class Answer:
    status: int
    data: dict

    @property
    def body(self):
        return jsonio.readable(self.data)


def fields(body, required=(), optional=()):
    """The named fields of a body, None for an optional one that isn't there. A field with no place here is refused,
    so that a slip of the pen doesn't pass for a setting."""
    unknown = sorted(set(body) - set(required) - set(optional))
    if unknown:
        raise BadRequest(f"unknown field {unknown[0]!r}")
    missing = [name for name in required if body.get(name) is None]
    if missing:
        raise BadRequest(f"field {missing[0]!r} is missing")
    return [body.get(name) for name in (*required, *optional)]
