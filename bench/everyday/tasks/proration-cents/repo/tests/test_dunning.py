import datetime as dt
import unittest

from tollbook import dunning

ISSUED = dt.date(2026, 11, 4)


def steps(cents):
    return [(r.day.isoformat(), r.kind) for r in dunning.schedule(ISSUED, cents)]


class Schedule(unittest.TestCase):
    def test_all_steps(self):
        self.assertEqual(steps(12900), [("2026-11-23", "friendly"), ("2026-12-02", "reminder"),
                                        ("2026-12-16", "final"), ("2026-12-30", "suspend")])

    def test_small_amounts(self):
        self.assertEqual(steps(99), [])
        self.assertEqual(steps(499), [("2026-11-23", "friendly")])
        self.assertEqual([kind for _, kind in steps(1999)], ["friendly", "reminder", "final"])

    def test_next_step(self):
        self.assertEqual(dunning.next_step(ISSUED, 12900, dt.date(2026, 11, 20)), "")
        self.assertEqual(dunning.next_step(ISSUED, 12900, dt.date(2026, 12, 15)), "reminder")


if __name__ == "__main__":
    unittest.main()
