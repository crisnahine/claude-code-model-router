"""Requests and responses, as the server loop hands them over."""
import json
from dataclasses import dataclass, field, replace
from typing import Dict
from urllib.parse import urlencode


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    body: bytes = b""

    def header(self, name, default=None):
        """A header, whatever the case of its name."""
        for key, value in self.headers.items():
            if key.lower() == name.lower():
                return value
        return default

    def target(self):
        """The path with the query, in one order for one meaning."""
        return self.path + ("?" + urlencode(sorted(self.query.items())) if self.query else "")

    def json(self):
        """The body as JSON. Raises ValueError when it isn't."""
        return json.loads(self.body.decode("utf-8"))


@dataclass(frozen=True)
class Response:
    status: int
    headers: Dict[str, str] = field(default_factory=dict)
    body: bytes = b""

    def with_headers(self, headers):
        """A new response with these headers on top of its own."""
        return replace(self, headers={**self.headers, **headers})


def json_response(status, value, headers=None):
    return Response(status, {"Content-Type": "application/json", **(headers or {})},
                    json.dumps(value, ensure_ascii=False).encode("utf-8"))
