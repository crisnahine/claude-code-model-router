import json
import unittest

from ropeyard.snapshots import FORMAT
from tests.helpers import NewBook


class ClosingMonths(unittest.TestCase):
    def setUp(self):
        self.book = NewBook(self)
        self.book.enter("2026-11-03T07:00", "fitted", "G-1", "north")
        self.book.enter("2026-11-03T16:00", "run", "north", "2:00")

    def test_a_month_is_closed(self):
        self.assertEqual(self.book("close-month", "2026-11"), "closed 2026-11")
        data = json.loads((self.book.folder / "snapshots" / "2026-11.json").read_text(encoding="utf-8"))
        self.assertEqual((data["format"], data["month"]), (FORMAT, "2026-11"))

    def test_answers_after_closing(self):
        self.book("close-month", "2026-11")
        self.book.enter("2026-12-01T16:00", "run", "north", "3:00")
        self.assertEqual(self.book("card", "G-1").splitlines()[-1], "G-1 is on North Chair, 5:00 h since the test, 5:00 h in all")
        self.book("close-month", "2026-12")
        self.assertEqual(self.book("hours").splitlines()[0], "North Chair    5:00 h")
        self.assertEqual(self.book("hours", "--on", "2026-11-05").splitlines()[0], "North Chair    2:00 h")

    def test_another_format_is_passed_over(self):
        self.book("close-month", "2026-11")
        path = self.book.folder / "snapshots" / "2026-11.json"
        path.write_text(json.dumps({"format": 0, "month": "2026-11", "what": "ever"}), encoding="utf-8")
        self.assertEqual(self.book("hours").splitlines()[0], "North Chair    2:00 h")


if __name__ == "__main__":
    unittest.main()
