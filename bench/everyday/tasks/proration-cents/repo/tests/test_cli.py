import contextlib
import io
import json
import unittest

from tests.helpers import ACCOUNTS
from tollbook.cli import main

LARKMOOR = str(ACCOUNTS / "larkmoor-cycles.json")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Commands(unittest.TestCase):
    def test_invoice(self):
        code, out, _ = run("invoice", LARKMOOR, "2")
        self.assertEqual((code, json.loads(out)["total"]), (0, 12729))
        self.assertIn("To pay", run("invoice", LARKMOOR, "2", "--text")[1])
        self.assertEqual(run("invoice", LARKMOOR, "9")[1], "null\n")

    def test_preview(self):
        code, out, _ = run("preview", LARKMOOR, "2026-08-20T10:00:00Z", "starter", "1")
        self.assertEqual((code, out), (1, ""))

    def test_ledger(self):
        code, out, _ = run("ledger", LARKMOOR, "--up-to", "12")
        self.assertEqual((code, len({line.split(";")[0] for line in out.split("\r\n")[1:] if line})), (0, 6))

    def test_mrr_and_reminders(self):
        self.assertIn("USD ", run("mrr", "2026-11-01")[1])
        self.assertEqual(run("reminders", "2026-11-04", "400")[1], "2026-11-23 friendly\n")

    def test_errors_go_to_stderr(self):
        code, out, err = run("invoice", str(ACCOUNTS / "nobody.json"), "1")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("tollbook: can't read"))


if __name__ == "__main__":
    unittest.main()
