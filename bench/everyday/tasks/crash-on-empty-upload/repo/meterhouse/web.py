"""What goes in and out of the application: a request, a response, and the bridge from WSGI."""
import json
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Any, Mapping
from urllib.parse import parse_qsl


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: Mapping[str, str] = field(default_factory=dict)
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes = b""

    def header(self, name: str, default: str = "") -> str:
        """A header by its name, however the client wrote the capitals."""
        for key, value in self.headers.items():
            if key.lower() == name.lower():
                return value
        return default

    def flag(self, name: str) -> bool:
        return self.query.get(name, "").lower() in ("1", "true", "yes")


@dataclass
class Response:
    status: int
    payload: Any = None
    content_type: str = "application/json"

    def body(self) -> bytes:
        if self.content_type == "application/json":
            return json.dumps(self.payload, ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n"
        return self.payload if isinstance(self.payload, bytes) else str(self.payload).encode("utf-8")


def request_from(environ) -> Request:
    headers = {key[5:].replace("_", "-").title(): value for key, value in environ.items() if key.startswith("HTTP_")}
    if environ.get("CONTENT_TYPE"):
        headers["Content-Type"] = environ["CONTENT_TYPE"]
    length = int(environ.get("CONTENT_LENGTH") or 0)
    return Request(
        method=environ["REQUEST_METHOD"].upper(),
        path=environ.get("PATH_INFO") or "/",
        query=dict(parse_qsl(environ.get("QUERY_STRING", ""), keep_blank_values=True)),
        headers=headers,
        body=environ["wsgi.input"].read(length) if length else b"",
    )


def wsgi(app):
    """The application as a WSGI callable, for `meterhouse serve` and for the server in production."""

    def call(environ, start_response):
        response = app.handle(request_from(environ))
        body = response.body()
        kind = response.content_type
        if kind.startswith("text/") or kind == "application/json":
            kind += "; charset=utf-8"
        start_response(
            f"{response.status} {HTTPStatus(response.status).phrase}",
            [("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")],
        )
        return [body]

    return call
