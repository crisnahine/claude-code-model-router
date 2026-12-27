import tempfile
import unittest
from pathlib import Path

from helpers import meter
from nightly.parse import read_feed

HEADER = "meter;read_on;value;unit;note;crew\n"


class ReadFeed(unittest.TestCase):
    def read(self, *lines, meters=()):
        known = {m.number: m for m in (meter(), *meters)}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "south-0001.csv"
            path.write_text(HEADER + "".join(line + "\n" for line in lines), encoding="utf-8")
            return read_feed(path, known)

    def test_units_and_decimal_comma(self):
        for value, unit in (("61.25", "m3"), ("61,25", "m3"), ("61250", "l")):
            got = self.read(f"S-200001;2026-06-02;{value};{unit};;S1")
            self.assertEqual([r.value_l for r in got.readings], [61_250])

    def test_no_access_is_no_reading(self):
        got = self.read("S-200001;2026-06-02;;;NA;S1")
        self.assertEqual((got.readings, got.turned_down, got.no_access), ([], [], 1))

    def test_a_later_line_replaces_an_earlier_one(self):
        got = self.read("S-200001;2026-06-02;16.4;m3;;S1", "S-200001;2026-06-02;61.4;m3;;S1")
        self.assertEqual([r.value_l for r in got.readings], [61_400])
        self.assertEqual(got.replaced, 1)

    def test_lines_that_are_turned_down(self):
        gone = meter("S-200002", removed_on="2026-05-01")
        got = self.read("S-999999;2026-06-02;61.4;m3;;S1", "S-200002;2026-06-02;61.4;m3;;S1",
                        "S-200001;2026-06-02;61.4;ft3;;S1", "S-200001;2026-06-02;6i.4;m3;;S1",
                        "S-200001;2026-06-02;100000;m3;;S1", "S-200001;02.06.2026;61.4;m3;;S1", meters=[gone])
        self.assertEqual(got.readings, [])
        self.assertEqual(got.turned_down, [
            (2, "unknown meter"), (3, "the meter was removed"), (4, "unknown unit"), (5, "no number"),
            (6, "more digits than the counter has"), (7, "no date")])


if __name__ == "__main__":
    unittest.main()
