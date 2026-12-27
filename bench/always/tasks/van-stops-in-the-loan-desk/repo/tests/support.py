"""A loan desk with a few copies and readers, worked by its commands."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from loandesk.cli import main


class DeskTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = str(self.folder / "desk.db")
        for barcode, kind in (("T1", "book"), ("T2", "book"), ("N1", "new"), ("F1", "film"), ("M1", "music")):
            self.do("add-copy", barcode, kind, "TAR", f"Title of {barcode}")
        for number, name in (("R1", "Ivo Crannage"), ("R2", "Jonna Petterdale"), ("R3", "Sunniva Aske")):
            self.do("add-reader", number, name)

    def do(self, *argv):
        """The lines that a command prints, joined; it has to work."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", self.db, *argv])
        self.assertEqual(code, 0, err.getvalue())
        return out.getvalue().rstrip("\n")

    def refused(self, *argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(main(["--db", self.db, *argv]), 2)
        return err.getvalue()
