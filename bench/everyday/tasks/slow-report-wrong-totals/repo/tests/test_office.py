"""The command line, the office pages and corrections by hand."""
import contextlib
import io
import json
import tempfile
import unittest

from coldbook import corrections, dates, money, serve
from coldbook.cli import main
from tests.helpers import store


class Commands(unittest.TestCase):
    def run_it(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_copy_then_report(self):
        with tempfile.TemporaryDirectory() as folder:
            code, out, err = self.run_it("--store", folder, "--calls", "--json", "stock", "2026-11-03")
        self.assertEqual((0, {"day": "2026-11-03", "rows": []}), (code, json.loads(out)))
        self.assertIn("calls to the store", err)

    def test_a_mistake_is_one_line(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual((1, "", "coldbook: not a month: '2026-1'\n"), self.run_it("--store", folder, "month", "2026-1"))


class Pages(unittest.TestCase):
    def test_pages(self):
        house = store()
        for path, text in (("/", "/month/2026-11"), ("/month/2026-11", "Month report, November 2026"),
                           ("/invoice/C001/2026-11", "202611-C001"), ("/dock/HAR/2026-11-03", "Door 2"),
                           ("/stock/2026-11-03", "In store"), ("/temps/2026-11-03", "No breach"),
                           ("/rates/2026-11-03/C002", "agreed")):
            with self.subTest(path):
                status, page = serve.answer(house, path)
                self.assertEqual(200, status)
                self.assertIn(text, page)

    def test_errors(self):
        self.assertEqual(404, serve.answer(store(), "/invoice/C003/2026-11")[0])
        self.assertEqual(404, serve.answer(store(), "/nothing")[0])
        self.assertEqual(400, serve.answer(store(), "/month/soon")[0])


class Corrections(unittest.TestCase):
    AT = "2026-12-04T08:12:00Z"

    def test_correct(self):
        house = store()
        corrections.correct(house, "moves", "M003", {"pallets": 11}, "iv", self.AT)
        self.assertEqual(11, house.read("moves", "M003")["pallets"])
        note = house.scan("audit", "at")[0]
        self.assertEqual(("iv", '{"pallets": 10}', '{"pallets": 11}'), (note["by"], note["before"], note["after"]))

    def test_remove(self):
        house = store()
        corrections.remove(house, "moves", "M003", "iv", self.AT)
        self.assertIsNone(house.read("moves", "M003"))
        self.assertIsNone(house.scan("audit", "row", "M003", "M003")[0]["after"])

    def test_a_row_keeps_its_customer(self):
        with self.assertRaises(ValueError):
            corrections.correct(store(), "moves", "M003", {"customer": "C001"}, "iv", self.AT)


class Small(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(("2028-02-01", "2028-02-29"), dates.bounds("2028-02"))
        self.assertEqual("2026-12-01", dates.add("2026-11-30", 1))
        self.assertEqual(3, len(dates.days("2026-11-29", "2026-12-01")))

    def test_money(self):
        self.assertEqual(3, money.convert(2, "1.2500"))
        self.assertEqual("-€1,204.05", money.text(-120405, "EUR"))
        self.assertEqual("kr 0.50", money.text(50, "DKK"))


if __name__ == "__main__":
    unittest.main()
