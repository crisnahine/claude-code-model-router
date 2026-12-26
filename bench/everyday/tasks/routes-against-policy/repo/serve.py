"""Serves the API with the standard library's server: python3 serve.py [port]. HIRE_ENV picks the environment."""
import json
import logging
import sys
from urllib.parse import parse_qsl
from wsgiref.simple_server import make_server

from hire.app import App
from hire.http import BadRequest, Request

REASONS = {200: "OK", 201: "Created", 202: "Accepted", 204: "No Content", 400: "Bad Request", 401: "Unauthorized",
           403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed", 409: "Conflict", 503: "Service Unavailable"}


def read_body(environ):
    length = int(environ.get("CONTENT_LENGTH") or 0)
    if not length:
        return {}
    try:
        return json.loads(environ["wsgi.input"].read(length))
    except ValueError:
        raise BadRequest("the body isn't JSON") from None


def wsgi(app):
    def respond(environ, start_response):
        headers = {name[5:].replace("_", "-"): value for name, value in environ.items() if name.startswith("HTTP_")}
        try:
            request = Request(environ["REQUEST_METHOD"], environ["PATH_INFO"], dict(parse_qsl(environ["QUERY_STRING"])),
                              headers, read_body(environ))
            response = app.handle(request)
        except BadRequest as error:
            response = error.response()
        body = response.encode()
        start_response(f"{response.status} {REASONS.get(response.status, 'Status')}",
                       [("Content-Type", response.content_type), ("Content-Length", str(len(body))),
                        *response.headers.items()])
        return [body]
    return respond


if __name__ == "__main__":
    app = App()
    logging.basicConfig(level=app.settings.log_level.upper())
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"{app.settings.environment}: http://127.0.0.1:{port}")
    make_server("127.0.0.1", port, wsgi(app)).serve_forever()
