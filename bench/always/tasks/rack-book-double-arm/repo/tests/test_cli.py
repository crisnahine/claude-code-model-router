import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from rackbook.cli import main


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "book.json"

    def run_it(self, line):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--book", str(self.file), *line.split()])
        return code, (out.getvalue() + err.getvalue()).strip()

    def test_the_book_stays_in_the_file(self):
        self.assertEqual(self.run_it("put B-1 5200 1450 A1 3"), (0, "B-1 lies on A1, arms 3 to 8"))
        self.assertEqual(self.run_it("find B-1"), (0, "B-1 lies on A1, arms 3 to 8"))
        self.assertEqual(json.loads(self.file.read_text())["arms"]["A1"]["8"], "B-1")

    def test_a_refusal_is_one_line_and_code_1(self):
        self.assertEqual(self.run_it("take B-9"), (1, "Refused: there is no bundle B-9"))
        self.assertFalse(self.file.exists())

    def test_show_and_free(self):
        self.run_it("put B-1 2000 300 B1 3")
        self.assertEqual(self.run_it("show B1")[1].splitlines()[3:5], ["   3  B-1", "   4  B-1"])
        self.assertEqual(self.run_it("free 9000"), (0, "A1 1-14\nA2 1-14\nD2 1-12\nC3 1-10"))
        self.assertEqual(self.run_it("free 13500"), (0, "A1 1-14\nA2 1-14"))

    def test_run_goes_on_after_a_refusal(self):
        lines = self.file.with_name("weekend.txt")
        lines.write_text("put B-1 2000 300 B1 3\n\ntake B-7\nput B-2 2000 300 B1 5\n")
        code, text = self.run_it(f"run {lines}")
        self.assertEqual(code, 1)
        self.assertIn("line 3: Refused: there is no bundle B-7", text)
        self.assertEqual(self.run_it("find B-2"), (0, "B-2 lies on B1, arms 5 to 6"))

    def test_loads(self):
        self.run_it("put B-1 2000 300 B1 3")
        self.run_it("put B-2 2000 200 B1 5")
        self.assertIn("B1 500 kg", self.run_it("loads")[1])


if __name__ == "__main__":
    unittest.main()
