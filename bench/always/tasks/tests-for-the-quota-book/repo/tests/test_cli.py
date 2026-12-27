import contextlib
import datetime
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from quotabook import cli

DATA = Path(__file__).resolve().parent.parent / "data"


class Commands(unittest.TestCase):
    def setUp(self):
        kept = tempfile.TemporaryDirectory()
        self.addCleanup(kept.cleanup)
        self.folder = Path(kept.name) / "data"
        shutil.copytree(DATA, self.folder)

    def run_command(self, *argv):
        said, wrong = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(wrong):
            code = cli.main(["--data", str(self.folder), *argv], today=datetime.date(2026, 11, 20))
        return code, said.getvalue()

    def test_left(self):
        self.assertEqual(self.run_command("left", "DM-12", "hake"), (0, "3360 kg of hake left\n"))

    def test_a_landing_is_kept(self):
        self.assertEqual(self.run_command("land", "2026-11-20", "DM-12", "hake", "60"), (0, "3300 kg of hake left\n"))
        self.assertEqual(self.run_command("left", "DM-12", "hake"), (0, "3300 kg of hake left\n"))

    def test_a_refused_landing_is_not(self):
        self.assertEqual(self.run_command("land", "2026-11-20", "DM-7", "hake", "51"), (1, ""))
        self.assertEqual(len(self.run_command("report")[1].splitlines()), 12)
