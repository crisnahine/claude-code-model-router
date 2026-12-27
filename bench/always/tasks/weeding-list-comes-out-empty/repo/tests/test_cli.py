import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from stacks.cli import main

SAMPLE = Path(__file__).parent.parent / "samples" / "ellerwick.sql"


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = str(Path(folder.name) / "try.db")

    def run_it(self, *argv, code=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(main(["--db", self.db, *argv]), code, err.getvalue())
        return (out if code == 0 else err).getvalue()

    def test_the_sample(self):
        self.assertIn("copies in", self.run_it("load", str(SAMPLE)))
        self.assertEqual(len(self.run_it("year", "2025").splitlines()), 4)
        self.assertTrue(self.run_it("holds", "MIL"))

    def test_an_empty_library(self):
        self.assertEqual(self.run_it("weeding", "MIL"), "nothing to withdraw at Millbrook\n")
        self.assertEqual(self.run_it("moves", "oxl"), "nothing to move from Oxley Green\n")

    def test_mistakes(self):
        self.assertIn("no branch XYZ", self.run_it("weeding", "XYZ", code=2))
        self.assertIn("not a day", self.run_it("weeding", "MIL", "--on", "30.11.2026", code=2))
        self.assertIn("no copy", self.run_it("renew", "E5", code=2))
