"""Just enough of a web framework for our small HTTP services."""
import json
import re
from http.client import responses
from wsgiref.simple_server import make_server


class Refused(Exception):
    """The request can't be met. The text is for whoever sent it."""

    def __init__(self, status: int, code: str, text: str):
        super().__init__(text)
        self.status, self.code, self.text = status, code, text


class Api:
    """A handler returns a status, an object for the body and, if it likes, headers as pairs."""

    def __init__(self):
        self._routes = []

    def on(self, method: str, pattern: str):
        def register(handler):
            self._routes.append((method, re.compile(pattern), handler))
            return handler
        return register

    def __call__(self, environ, start_response):
        try:
            status, answer, *headers = self._find(environ)
        except Refused as exc:
            status, answer, headers = exc.status, {"error": exc.code, "text": exc.text}, []
        raw = json.dumps(answer).encode("utf-8")
        start_response(f"{status} {responses[status]}",
                       [("Content-Type", "application/json"), ("Content-Length", str(len(raw))), *headers])
        return [raw]

    def _find(self, environ):
        path = environ.get("PATH_INFO", "/")
        for method, pattern, handler in self._routes:
            found = pattern.fullmatch(path)
            if found and method == environ["REQUEST_METHOD"]:
                return handler(environ, **found.groupdict())
        raise Refused(404, "not_found", "There is nothing at this address.")


def customer_of(environ) -> str:
    """The gateway has checked the session and tells us whose it is."""
    customer = environ.get("HTTP_X_CUSTOMER", "")
    if not re.fullmatch(r"c\d+", customer):
        raise Refused(401, "signed_out", "Please sign in.")
    return customer


def body_of(environ) -> bytes:
    return environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH") or 0))


def serve(api: Api, port: int) -> None:
    make_server("", port, api).serve_forever()
