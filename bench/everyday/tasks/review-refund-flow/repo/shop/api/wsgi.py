"""The API as a WSGI application, for the web server."""
import http.client
import urllib.parse

from shop import config, db
from shop.api.app import App
from shop.api.http import Request
from shop.gateway import PaywickGateway

MAX_BODY = 1 << 20


def _request(environ):
    length = int(environ.get("CONTENT_LENGTH") or 0)
    headers = {
        name[5:].replace("_", "-").lower(): value for name, value in environ.items() if name.startswith("HTTP_")
    }
    return Request(
        method=environ["REQUEST_METHOD"],
        path=environ.get("PATH_INFO") or "/",
        body=environ["wsgi.input"].read(min(length, MAX_BODY)),
        headers=headers,
        query=dict(urllib.parse.parse_qsl(environ.get("QUERY_STRING", ""))),
    )


def application(environ, start_response):
    conn = db.connect(config.DATABASE)
    try:
        response = App(conn, PaywickGateway()).handle(_request(environ))
    finally:
        conn.close()
    body = response.encoded()
    reason = http.client.responses.get(response.status, "Unknown")
    start_response(
        f"{response.status} {reason}",
        [("Content-Type", "application/json"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")],
    )
    return [body]
