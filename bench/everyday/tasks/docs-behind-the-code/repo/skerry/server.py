"""The proxy itself: one request in, one answer out. The HTTP part around it only moves bytes."""
import http.server
import signal
import threading
import time

from skerry import access, fetch, logs, metrics, reload, sweep, upstreams
from skerry.cache import Store


class Proxy:
    def __init__(self, settings, routes, tokens=None, fetcher=fetch.fetch):
        self.settings, self.routes, self.fetcher = settings, routes, fetcher
        self.store = Store(settings)
        self.gate = access.Gate(settings, tokens)
        self.counters = metrics.Counters()
        self.pool = fetch.Pool(settings["fetch.pool_size"])
        self.busy = 0
        self.lock = threading.Lock()

    def apply(self, new, tokens=None):
        """Take over a new config and its tokens. Returns the names that wait for a restart."""
        self.settings, waiting = reload.plan(self.settings, new)
        self.gate.tokens = tokens or {}
        self.store.settings = self.gate.settings = self.settings
        return waiting

    def link(self, path, host):
        """The address that a page of ours gives for a path: under server.base_url where it is set, else under the
        name that the client used."""
        base = self.settings["server.base_url"] or f"http://{host}"
        return base.rstrip("/") + path

    def front(self, host):
        """The page at /: a line with the address of each index, to be copied into the config of a client."""
        return "".join(f"{self.link(prefix, host)}\n" for prefix in sorted(dict(self.routes))).encode()

    def handle(self, path, address, token=None, now=None, host="localhost"):
        """(status, body) for a GET. `host` is the name under which the client asked."""
        now = int(time.time() * 1000) if now is None else now
        with self.lock:
            if self.busy >= self.settings["server.max_clients"]:
                self.counters.add("refused", reason="busy")
                return 503, b"busy\n"
            self.busy += 1
        try:
            return self.answer(path, address, token, now, host)
        finally:
            with self.lock:
                self.busy -= 1

    def answer(self, path, address, token, now, host):
        verdict, detail = self.gate.decide(address, token, now)
        if verdict != "ok":
            self.counters.add("refused", reason=detail)
            return (401 if "token" in detail else 403), f"{detail}\n".encode()
        if path == "/" and upstreams.address(self.routes, path) is None:
            return 200, self.front(host)
        entry = self.store.fresh(path, now)
        if entry is not None:
            body = self.store.body(path, now)
            if body is not None:
                self.counters.add("requests", outcome="hit")
                self.counters.add("bytes_served", len(body))
                return entry.status, body
        if self.settings["cache.offline"]:
            self.counters.add("requests", outcome="offline")
            return 504, b"not in the cache, and Skerry is offline\n"
        url = upstreams.address(self.routes, path)
        if url is None:
            return 404, b"no upstream for this path\n"
        try:
            with self.pool:
                status, body = self.fetcher(self.settings, url)
        except fetch.FetchError as error:
            self.counters.add("requests", outcome="failed")
            return 502, f"{error}\n".encode()
        if status in (200, 404, 410):
            self.store.keep(path, body, now, status)
        self.counters.add("requests", outcome="miss")
        self.counters.add("bytes_served", len(body))
        return status, body


class Limited(http.server.ThreadingHTTPServer):
    """A server that answers on a fixed number of threads."""

    daemon_threads = True

    def __init__(self, where, handler, workers):
        super().__init__(where, handler)
        self.slots = threading.BoundedSemaphore(workers)

    def process_request_thread(self, request, client_address):
        with self.slots:
            super().process_request_thread(request, client_address)


def serve(settings, routes, tokens=None, read_again=None):
    """Answer requests until the process ends. `read_again` gives new (settings, tokens) on a hang-up signal."""
    log = logs.setup(settings)
    proxy = Proxy(settings, routes, tokens)
    proxy.store.open()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.connection.settimeout(proxy.settings["server.request_timeout"] / 1000)
            scheme, _, token = self.headers.get("Authorization", "").partition(" ")
            token = token if scheme == "Bearer" else None
            host = self.headers.get("Host") or "{}:{}".format(*self.server.server_address[:2])
            status, body = proxy.handle(self.path, self.client_address[0], token, host=host)
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, form, *args):
            log.info(form % args)

    def hang_up(*_):
        try:
            waiting = proxy.apply(*read_again())
        except Exception as error:  # A config file with a fault must not end a proxy that runs.
            log.error("the new config was not taken over: %s", error)
            return
        logs.setup(proxy.settings)
        log.info("took over the new config; waiting for a restart: %s", ", ".join(waiting) or "nothing")

    if read_again:
        signal.signal(signal.SIGHUP, hang_up)
    sweeper = sweep.Sweeper(proxy.store, lambda dropped: dropped and proxy.counters.add("swept", dropped))
    sweeper.start()
    if settings["metrics.enabled"]:
        serve_metrics(settings, proxy.counters)
    server = Limited((settings["server.address"], settings["server.port"]), Handler, settings["server.workers"])
    log.info("listening on %s port %s", settings["server.address"], settings["server.port"])
    try:
        server.serve_forever()
    finally:
        sweeper.stop()
        server.server_close()


def serve_metrics(settings, counters):
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = counters.page().encode()
            self.send_response(200 if self.path == "/metrics" else 404)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.end_headers()
            self.wfile.write(body if self.path == "/metrics" else b"")

        def log_message(self, form, *args):
            pass

    page = http.server.ThreadingHTTPServer((settings["metrics.address"], settings["metrics.port"]), Page)
    threading.Thread(target=page.serve_forever, name="skerry-metrics", daemon=True).start()
    return page
