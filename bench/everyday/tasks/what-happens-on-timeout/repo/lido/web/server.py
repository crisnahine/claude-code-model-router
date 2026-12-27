"""The WSGI side. `python3 -m lido.web.server PORT` starts it for development. In production gunicorn runs `wsgi`."""
import json
import os
import sys
from http.client import responses as REASONS

from lido.web.router import Request

_app = None


def wsgi(environ, start_response):
    global _app
    if _app is None:
        from lido.app import create
        _app = create(dsn=os.environ["LIDO_DSN"])
    answer = _app.handle(to_request(environ))
    raw = json.dumps(answer.body(), ensure_ascii=False).encode("utf-8")
    headers = [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(raw)))]
    start_response(f"{answer.status} {REASONS[answer.status]}", headers + sorted(answer.headers.items()))
    return [raw]


def to_request(environ) -> Request:
    length = int(environ.get("CONTENT_LENGTH") or 0)
    try:
        body = json.loads(environ["wsgi.input"].read(length)) if length else {}
    except ValueError:
        body = {}
    customer = environ.get("HTTP_X_CUSTOMER", "")
    return Request(
        method=environ["REQUEST_METHOD"], path=environ.get("PATH_INFO", "/"), body=body if isinstance(body, dict) else {},
        customer=int(customer) if customer.isdigit() else 0, language=environ.get("HTTP_ACCEPT_LANGUAGE", "en")[:2].lower())


if __name__ == "__main__":
    from wsgiref.simple_server import make_server
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"Lido listens on http://localhost:{port}")
    make_server("", port, wsgi).serve_forever()
