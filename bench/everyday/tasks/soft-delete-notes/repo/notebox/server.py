"""Puts the API behind HTTP, on localhost alone. The proxy in front of it signs people in and names them in X-Person."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from notebox import api, db, times

LARGEST_BODY = 1_000_000


def handler_for(path):
    class Handler(BaseHTTPRequestHandler):
        def answer(self):
            body = None
            length = int(self.headers.get("Content-Length") or 0)
            if length > LARGEST_BODY:
                return self.send(413, {"error": "that is too much for a note"})
            if length:
                try:
                    body = json.loads(self.rfile.read(length))
                except ValueError:
                    return self.send(400, {"error": "the body is no JSON"})
            database = db.connect(path)
            try:
                status, data = api.handle(database, self.command, self.path, self.headers.get("X-Person", ""), body,
                                          times.now())
            finally:
                database.close()
            return self.send(status, data)

        do_GET = do_POST = do_PUT = do_DELETE = answer

        def send(self, status, data):
            raw = b"" if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass  # the proxy keeps the log

    return Handler


def serve(path, port):
    HTTPServer(("127.0.0.1", port), handler_for(path)).serve_forever()
