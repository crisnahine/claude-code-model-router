import io
import unittest

from helpers import filled, meter, reading
from nightly import feeds, runlog
from nightly.load import batches, load_readings, usage_litres
from nightly.meters import of_area


class Usage(unittest.TestCase):
    def test_since_the_last_value(self):
        self.assertEqual(usage_litres(meter(value=50_000), reading(value=80_000)), 30_000)

    def test_a_new_counter_starts_at_zero(self):
        self.assertEqual(usage_litres(meter(value=50_000), reading(value=4_000, note="EX")), 4_000)

    def test_a_counter_past_its_end(self):
        self.assertEqual(usage_litres(meter(value=99_990_000), reading(value=12_000)), 22_000)


class Load(unittest.TestCase):
    def setUp(self):
        self.numbers = ["S-200003", "S-200001", "S-200005", "S-200002", "S-200004"]
        self.con = filled(*(meter(n) for n in self.numbers))
        with self.con:
            self.con.execute("INSERT INTO feeds VALUES ('south-0001.csv', 'south', 1, 'waiting', 0, 0)")

    def test_batches_follow_the_meter_numbers(self):
        got = batches([reading(n) for n in self.numbers], 2)
        self.assertEqual([[r.meter[-1] for r in batch] for batch in got], [["1", "2"], ["3", "4"], ["5"]])

    def test_goes_on_after_the_last_batch(self):
        with self.con:
            self.con.execute("UPDATE feeds SET batches_done = 2")
        feed, = feeds.waiting(self.con, "south")
        run = runlog.Run(self.con, "import south", io.StringIO())
        load_readings(self.con, run, feed, [reading(n) for n in self.numbers], of_area(self.con, "south"), 2)
        rows = self.con.execute("SELECT meter, usage_l FROM readings").fetchall()
        self.assertEqual([tuple(row) for row in rows], [("S-200005", 30_000)])


if __name__ == "__main__":
    unittest.main()
