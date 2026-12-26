import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tests.helpers import customer
from tradebook.cli import main
from tradebook.store import Store


class CliTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name) / "register.json")
        Store([customer("ZW01045", credit_limit=125000), customer("ZW01058", name="Schildersbedrijf Mulder")], self.path).save()

    def run_it(self, *words):
        """(exit code, stdout, stderr)"""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--store", self.path, "--today", "2026-03-07", *words])
        return code, out.getvalue(), err.getvalue()

    def test_show(self):
        code, out, _ = self.run_it("show", "zw01045")
        self.assertEqual(code, 0)
        self.assertIn("credit_limit    € 1,250.00\n", out)
        code, out, err = self.run_it("show", "ZW09999")
        self.assertEqual((code, out, err), (1, "", "tradebook: no customer ZW09999\n"))

    def test_find(self):
        self.assertEqual(self.run_it("find", "mulder")[1], "ZW01058  Schildersbedrijf Mulder, Zwolle (NL)\n")

    def test_close(self):
        self.assertEqual(self.run_it("close", "ZW01045", "2026-06-30")[0], 0)
        record = Store.load(self.path).get("ZW01045")
        self.assertEqual((record["closed_on"], record["updated_on"]), ("2026-06-30", "2026-03-07"))
        self.assertEqual(self.run_it("close", "ZW01045", "2020-01-01")[0], 1)

    def test_new_ref(self):
        self.assertEqual(self.run_it("new-ref", "zw")[1], "ZW01061\n")
        self.assertEqual(self.run_it("new-ref", "EN")[0], 1)

    def test_a_slip_on_the_command_line(self):
        with self.assertRaises(SystemExit) as caught:
            self.run_it("close", "ZW01045", "tomorrow")
        self.assertEqual(caught.exception.code, 2)
