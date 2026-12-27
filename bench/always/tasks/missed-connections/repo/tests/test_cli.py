import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from hub.cli import main
from tests.support import NOW, box, hub


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "hub.json"
        self.file.write_text(json.dumps(hub(X1=box(), X2=box("D2"))), encoding="utf-8")

    def run_it(self, *words):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--file", str(self.file), "--now", NOW, *words])
        return code, (out.getvalue() + err.getvalue()).strip()

    def test_book(self):
        self.assertEqual(self.run_it("book", "X1", "D1"), (0, "X1 is on D1"))
        self.assertEqual(self.run_it("boxes", "D1"), (0, "X1  40 ft  25000 kg  A1  Tessel Flour"))
        self.assertEqual(self.run_it("journal"), (0, f"{NOW}  booked  X1  D1"))

    def test_a_refusal_changes_nothing(self):
        before = self.file.read_bytes()
        self.assertEqual(self.run_it("book", "X1", "D9"), (1, "Refused: there is no D9 among the trains"))
        self.assertEqual(self.file.read_bytes(), before)

    def test_trains(self):
        text = self.run_it("trains")[1].splitlines()
        self.assertEqual([line.split()[0] for line in text], ["D1", "D2", "D3"])
        self.assertIn("8 units", text[1])

    def test_gone(self):
        self.assertEqual(self.run_it("gone", "D2"), (0, "D2 is gone"))
        self.assertEqual(json.loads(self.file.read_text(encoding="utf-8"))["boxes"]["X2"]["status"], "gone")


if __name__ == "__main__":
    unittest.main()
