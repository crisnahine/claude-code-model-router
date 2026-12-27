import json
import unittest

from tests.helpers import NewBook


class LateEntries(unittest.TestCase):
    """What is entered or voided after a month was closed counts as if it had been there before."""

    def setUp(self):
        self.book = NewBook(self)
        self.book.enter("2026-10-01T07:00", "fitted", "G-1", "lake")
        self.mistake = self.book.enter("2026-10-20T16:00", "run", "north", "50:00").split()[-1]
        self.book("close-month", "2026-10")
        self.book.enter("2026-11-20T16:00", "run", "north", "2:00")
        self.book("close-month", "2026-11")
        self.book.enter("2026-12-05T16:00", "run", "north", "3:00")

    def stands(self, *on):
        return self.book("card", "G-1", *on).splitlines()[-1]

    def test_fitted_two_months_ago(self):
        self.book.enter("2026-10-10T07:00", "fitted", "G-1", "north")
        self.assertEqual(self.stands(), "G-1 is on North Chair, 55:00 h since the test, 55:00 h in all")
        self.book("close-month", "2026-12")
        self.assertEqual(self.stands(), "G-1 is on North Chair, 55:00 h since the test, 55:00 h in all")
        self.assertEqual(self.stands("--on", "2026-11-30"), "G-1 is on North Chair, 52:00 h since the test, 52:00 h in all")

    def test_voided_two_months_later(self):
        self.book.enter("2026-12-06T09:00", "void", self.mistake)
        self.assertEqual(self.book("hours").splitlines()[0], "North Chair    5:00 h")
        self.assertEqual(self.book("hours", "--on", "2026-11-30").splitlines()[0], "North Chair    2:00 h")
        self.assertEqual(self.book("hours", "--on", "2026-10-25").splitlines()[0], "North Chair    0:00 h")

    def test_snapshots_of_format_2_are_not_trusted(self):
        for path in (self.book.folder / "snapshots").glob("*.json"):
            path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "format": 2, "lifts": {"north": 1}}), encoding="utf-8")
        self.assertEqual(self.book("hours").splitlines()[0], "North Chair    55:00 h")

    def test_closing_again(self):
        self.book.enter("2026-10-10T07:00", "fitted", "G-1", "north")
        self.book("close-month", "2026-11")
        data = json.loads((self.book.folder / "snapshots" / "2026-11.json").read_text(encoding="utf-8"))
        self.assertEqual(data["parts"]["G-1"]["total"], 52 * 60)


if __name__ == "__main__":
    unittest.main()
