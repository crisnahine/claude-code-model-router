"""A small world for the tests: two sites, their meters and three people."""
import datetime
import logging
import unittest

from meterhouse.app import App
from meterhouse.store import Store
from meterhouse.web import Request

NOW = datetime.datetime(2026, 12, 2, 7, 45)
METERS = [
    ("P-101", "mill", "1", "power"), ("W-102", "mill", "1", "water"),
    ("P-103", "mill", "2", "power"), ("W-104", "mill", "2", "water"),
    ("P-105", "mill", "Shop", "power"), ("H-106", "mill", "Shop", "heat"),
    ("P-201", "kiln", "1", "power"),
]


class WorldCase(unittest.TestCase):
    def setUp(self):
        self.now = NOW
        self.store = Store()
        self.addCleanup(self.store.close)
        self.store.add_site("mill", "Mill Court", "2 Mill Lane, Orrelby")
        self.store.add_site("kiln", "Kiln Cottages", "9 Kiln Road, Pell", closed_on="2026-03-31")
        for meter in METERS:
            self.store.add_meter(*meter)
        for login, role in (("ada", "manager"), ("cato", "clerk"), ("rhea", "reader")):
            self.store.add_person(login, login.title(), role)
            self.store.add_token(f"token-{login}", login, "2026-12-31")
        self.app = App(self.store, lambda: self.now)
        logging.getLogger("meterhouse").addHandler(logging.NullHandler())

    def ask(self, method, path, body=b"", who="cato", media="text/csv", query=None, **headers):
        if who:
            headers["Authorization"] = f"Bearer token-{who}"
        if media:
            headers["Content-Type"] = media
        body = body.encode("utf-8") if isinstance(body, str) else body
        return self.app.handle(Request(method, path, query or {}, headers, body))

    def send(self, kind, body, site="mill", **more):
        return self.ask("POST", f"/sites/{site}/{kind}", body, **more)

    def assertRefused(self, answer, status, code, line=None):
        self.assertEqual((answer.status, answer.payload["error"], answer.payload["line"]), (status, code, line), answer.payload)

    def log(self, site="mill"):
        """The import log, the oldest first: kind, outcome, code, line, rows."""
        return [(e["kind"], e["outcome"], e["code"], e["line"], e["rows"]) for e in reversed(self.store.imports(site, 500))]
