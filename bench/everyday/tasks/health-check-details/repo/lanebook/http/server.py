"""The app behind the WSGI server of the standard library. It answers one request after the other."""
from http import HTTPStatus
from urllib.parse import parse_qsl
from wsgiref.simple_server import WSGIRequestHandler, make_server

from lanebook.http.messages import Request

LONGEST_BODY = 64 * 1024


def request_of(environ):
    size = min(int(environ.get("CONTENT_LENGTH") or 0), LONGEST_BODY)
    headers = {name[5:].replace("_", "-").lower(): value for name, value in environ.items() if name.startswith("HTTP_")}
    return Request(environ["REQUEST_METHOD"], environ.get("PATH_INFO") or "/", dict(parse_qsl(environ.get("QUERY_STRING", ""))),
                   headers, environ["wsgi.input"].read(size) if size else b"")


def wsgi(app):
    def serve(environ, start_response):
        response = app.handle(request_of(environ))
        start_response(f"{response.status} {HTTPStatus(response.status).phrase}", list(response.headers.items()))
        return [response.body]
    return serve


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        """The load balancer has the log of requests."""


def run(app, port):
    with make_server("", port, wsgi(app), handler_class=Quiet) as server:
        server.serve_forever()
