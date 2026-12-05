"""python -m service_base.serve <service>: serve one service on its configured port."""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from .context import Context


def main(name):
    service_dir = Path(__file__).resolve().parents[3] / "services" / name
    sys.path.append(str(service_dir))
    ctx = Context(service_dir)
    app = __import__(name).create_app(ctx)

    class Serve(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers.get("content-length", 0))
            body = json.loads(self.rfile.read(size) or b"{}")
            resp = app.dispatch(f"POST {self.path}", SimpleNamespace(json=body, params={}, query={},
                                                                    headers=dict(self.headers)))
            self.send_response(resp.status)
            self.end_headers()
            self.wfile.write(json.dumps(resp.body).encode("utf-8"))

    port = ctx.settings.get("server", {}).get("port", 8000)
    ThreadingHTTPServer(("127.0.0.1", port), Serve).serve_forever()


if __name__ == "__main__":
    main(sys.argv[1])
