import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from pigeonhole.cli import DATA, main
from tests.helpers import mail


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = self.folder / "cases.json"
        shutil.copy(DATA / "cases.json", self.store)

    def run_it(self, *words):
        """The exit code and what was printed."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--store", str(self.store), "--today", "2026-11-20", *words])
        return code, out.getvalue() + err.getvalue()

    def test_list_by_status(self):
        code, text = self.run_it("list", "--status", "waiting")
        self.assertEqual(code, 0)
        self.assertEqual([line.split()[0] for line in text.splitlines()], ["WH-1026", "WH-1027", "WH-1029", "WH-1035"])

    def test_show(self):
        code, text = self.run_it("show", "wh-1030")
        self.assertEqual(code, 0)
        self.assertIn("New seal. Ten minutes.", text)

    def test_show_a_case_that_isnt_there(self):
        self.assertEqual(self.run_it("show", "WH-9999")[0], 1)

    def test_take_saves(self):
        path = self.folder / "mail.eml"
        path.write_bytes(mail(subject="A lost key", text="I found a key."))
        self.assertEqual(self.run_it("take", str(path))[0], 0)
        self.assertIn("WH-1043", self.run_it("list")[1])

    def test_a_mail_that_isnt_there(self):
        self.assertEqual(self.run_it("take", str(self.folder / "none.eml"))[0], 1)

    def test_the_cases_we_ship_are_sound(self):
        self.assertEqual(self.run_it("check"), (0, ""))
