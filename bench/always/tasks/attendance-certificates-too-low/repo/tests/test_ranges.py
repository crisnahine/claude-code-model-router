import unittest
from collections import namedtuple
from datetime import date

from termbook import days, ranges

Run = namedtuple("Run", "first last name")


def run(first, last, name=""):
    return Run(date(2026, 3, first), date(2026, 3, last), name)


def join(earlier, later):
    return Run(earlier.first, max(earlier.last, later.last), earlier.name + later.name)


class Ranges(unittest.TestCase):
    def test_joined(self):
        runs = [run(9, 10, "c"), run(1, 4, "a"), run(3, 8, "b"), run(12, 12, "d")]
        self.assertEqual([run(1, 10, "abc"), run(12, 12, "d")], ranges.joined(runs, join))
        self.assertEqual([run(1, 20, "ab")], ranges.joined([run(1, 20, "a"), run(5, 6, "b")], join))
        self.assertEqual([], ranges.joined([], join))

    def test_covering(self):
        runs = [run(1, 4), run(10, 10)]
        self.assertEqual([None, runs[0], runs[0], None, runs[1], None],
                         [ranges.covering(runs, date(2026, *day)) for day in ((2, 28), (3, 1), (3, 4), (3, 5), (3, 10), (3, 11))])

    def test_between(self):
        first, last = date(2026, 3, 3), date(2026, 3, 12)
        self.assertEqual([(date(2026, 3, 5), date(2026, 3, 9)), (date(2026, 3, 11), last)],
                         ranges.between([run(1, 4), run(10, 10), run(20, 21)], first, last))
        self.assertEqual([], ranges.between([run(1, 30)], first, last))


class Days(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(("Mon 2 Mar", "2 March 2026"), (days.short(date(2026, 3, 2)), days.long(date(2026, 3, 2))))
        self.assertEqual((1110, "18:30"), (days.clock("18:30"), days.on_clock(1110)))
        self.assertEqual((date(2026, 12, 1), date(2026, 12, 31)), days.month("2026-12"))
        self.assertEqual((date(2028, 2, 1), date(2028, 2, 29)), days.month("2028-02"))
