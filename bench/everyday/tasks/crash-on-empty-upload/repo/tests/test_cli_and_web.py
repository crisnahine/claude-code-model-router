import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path

from meterhouse import cli
from meterhouse.web import wsgi
from tests.support import WorldCase

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.run_command("init", str(SAMPLES / "setup.json"))

    def run_command(self, *args):
        out = io.StringIO()
        code = cli.main(["--db", str(self.folder / "try.db"), *args], lambda: datetime.datetime(2026, 12, 1, 6), out)
        return code, out.getvalue()

    def send(self, site, kind, *names, more=()):
        return self.run_command("import", "--token", "sample-clerk", *more, site, kind, *(str(SAMPLES / name) for name in names))

    def test_the_samples(self):
        for site, kind, names, rows in (
                ("quayside", "readings", ["readings-quayside-2026-10.csv", "readings-quayside-2026-11.csv"], 28),
                ("tannery-row", "readings", ["readings-tannery-row-2026-11.csv"], 27),
                ("quayside", "tenants", ["tenants-quayside.csv"], 14),
                ("quayside", "tariffs", ["tariffs-gridmoor-2026-11.csv"], 2)):
            code, out = self.send(site, kind, *names)
            self.assertEqual((code, [json.loads(line.partition(": ")[2])["rows"] for line in out.splitlines()]), (0, [rows] * len(names)))
        self.send("quayside", "tariffs", "tariffs-pellrun-2026.csv")
        code, out = self.run_command("statement", "quayside", "4B", "2026-11")
        self.assertEqual(code, 0)
        self.assertIn("76.25", out)

    def test_a_refused_file(self):
        code, out = self.send("tannery-row", "readings", "readings-quayside-2026-10.csv")
        self.assertEqual((code, json.loads(out.partition(": ")[2])["error"]), (1, "bad_row"))

    def test_looking_alone(self):
        self.assertEqual(self.send("quayside", "tenants", "tenants-quayside.csv", more=["--check"])[0], 0)
        self.assertEqual(self.run_command("statement", "quayside", "4B", "2026-11")[0], 1)


class Wsgi(WorldCase):
    def test_a_request_from_a_server(self):
        body = b"unit,name,moved_in\n1,Orla Finch,2021-05-01\n"
        started = []
        out = wsgi(self.app)({
            "REQUEST_METHOD": "POST", "PATH_INFO": "/sites/mill/tenants", "QUERY_STRING": "check=1", "CONTENT_TYPE": "text/csv",
            "CONTENT_LENGTH": str(len(body)), "HTTP_AUTHORIZATION": "Bearer token-cato", "wsgi.input": io.BytesIO(body + b"more"),
        }, lambda status, headers: started.append((status, dict(headers))))
        self.assertEqual(json.loads(b"".join(out)), {"rows": 1, "new": 1, "left": 0})
        self.assertEqual(started[0][0], "200 OK")
        self.assertEqual(started[0][1]["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(self.store.tenants("mill"), [])
