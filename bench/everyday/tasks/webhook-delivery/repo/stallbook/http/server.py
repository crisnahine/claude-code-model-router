"""A small server for the API. One thread answers the requests and, between them, runs the background jobs."""
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

from stallbook.http.messages import Request

LARGEST_BODY = 1024 * 1024


def _handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = "Stallbook"

        def _answer(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > LARGEST_BODY:
                self.send_error(413)
                return
            parts = urlsplit(self.path)
            answer = app.handle(Request(self.command, parts.path, dict(parse_qsl(parts.query)),
                                        dict(self.headers.items()), self.rfile.read(length)))
            body = answer.body
            self.send_response(answer.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = do_PUT = do_DELETE = _answer

        def log_message(self, form, *values):
            sys.stderr.write(f"{app.clock.now_text()} {form % values}\n")

    return Handler


class _Server(HTTPServer):
    """Runs App.tick every `tick_seconds`, between two requests."""

    def __init__(self, app):
        self.app = app
        self._last_tick = 0.0
        super().__init__((app.config.host, app.config.port), _handler(app))

    def service_actions(self):
        if time.monotonic() - self._last_tick < self.app.config.tick_seconds:
            return
        self._last_tick = time.monotonic()
        try:
            self.app.tick()
        except Exception as why:
            sys.stderr.write(f"{self.app.clock.now_text()} tick failed: {why!r}\n")


def serve(app):
    server = _Server(app)
    print(f"stallbook answers on http://{app.config.host}:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
