"""The office pages: each report as text at an address of its own, from one process that runs all day."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import unquote, urlsplit

from .reports import dock, invoice, month, ratecard, stock, temps

INDEX = """Coldbook

/month/2026-11           the month report
/invoice/C014/2026-11    an invoice
/dock/HAR/2026-11-03     the dock sheet of a site
/stock/2026-11-30        what is in the stores
/temps/2026-11-03        chambers out of their range
/rates/2026-11-03        the rate card, and /rates/2026-11-03/C014 for a customer
"""


def answer(store, path):
    """(status, text) for an address."""
    parts = [unquote(part) for part in urlsplit(path).path.split("/") if part]
    try:
        if not parts:
            return 200, INDEX
        if parts[0] == "month" and len(parts) == 2:
            return 200, month.page(month.build(store, parts[1]))
        if parts[0] == "invoice" and len(parts) == 3:
            found = invoice.build(store, parts[1], parts[2])
            return (200, invoice.page(found)) if found else (404, "No invoice for that month\n")
        if parts[0] == "dock" and len(parts) == 3:
            return 200, dock.page(dock.build(store, parts[1], parts[2]))
        if parts[0] == "stock" and len(parts) == 2:
            return 200, stock.page(stock.build(store, parts[1]))
        if parts[0] == "temps" and len(parts) == 2:
            return 200, temps.page(temps.build(store, parts[1]))
        if parts[0] == "rates" and len(parts) in (2, 3):
            return 200, ratecard.page(ratecard.build(store, *parts[1:]))
    except ValueError as err:
        return 400, f"{err}\n"
    return 404, "No such page\n"


def run(store, host, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, text = answer(store, self.path)
            body = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, form, *args):
            pass

    HTTPServer((host, port), Handler).serve_forever()
