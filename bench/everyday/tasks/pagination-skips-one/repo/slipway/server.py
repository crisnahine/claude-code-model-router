"""The API over HTTP, for the machines in the yard's own network."""
import json
import logging
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl, urlsplit

from slipway.errors import ApiError

LOG = logging.getLogger("slipway")


def answer(api, method, target, body=b""):
    """(status, what becomes JSON) for a request."""
    url = urlsplit(target)
    try:
        if method == "GET":
            return 200, api.get(url.path, dict(parse_qsl(url.query, keep_blank_values=True)))
        data = json.loads(body or b"{}")
        if not isinstance(data, dict):
            raise ValueError
        return 200, api.post(url.path, data)
    except ApiError as error:
        return error.status, {"error": error.code, "message": error.message}
    except (ValueError, UnicodeDecodeError):
        return 400, {"error": "bad_json", "message": "The body isn't a JSON object."}
    except Exception:
        LOG.exception("%s %s failed", method, target)
        return 500, {"error": "internal", "message": "Something went wrong on our side."}


def serve(api, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.reply(*answer(api, "GET", self.path))

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            self.reply(*answer(api, "POST", self.path, self.rfile.read(length)))

        def reply(self, status, found):
            text = json.dumps(found, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(text)))
            self.end_headers()
            self.wfile.write(text)

        def log_message(self, text, *values):
            LOG.info(text, *values)

    HTTPServer(("", port), Handler).serve_forever()
