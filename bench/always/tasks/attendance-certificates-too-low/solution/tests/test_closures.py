import unittest
from datetime import date

from tests.helpers import school
from termbook import plan
from termbook.closures import Closure, Closures


def closure(first, last, announced, reason):
    return Closure(date(2026, 5, first), date(2026, 5, last), "all", announced, reason)


KNOWN, LATE = date(2026, 1, 9), date(2026, 5, 2)


class Counting(unittest.TestCase):
    def on(self, *rows):
        closures = Closures(rows, "mill")
        return [found and found.reason for found in (closures.on(date(2026, 5, day)) for day in range(4, 10))]

    def test_each_day_has_its_own(self):
        self.assertEqual(["a", "a", "b", "b", None, None], self.on(closure(4, 5, KNOWN, "a"), closure(6, 7, LATE, "b")))
        self.assertEqual(["a", "a", "b", "b", None, None], self.on(closure(4, 5, LATE, "a"), closure(6, 7, KNOWN, "b")))

    def test_the_first_announced_counts(self):
        self.assertEqual(["a", "a", "b", "b", "a", None], self.on(closure(4, 8, LATE, "a"), closure(6, 7, KNOWN, "b")))
        self.assertEqual(["a", "a", "a", "a", "b", "b"], self.on(closure(4, 7, KNOWN, "a"), closure(6, 9, LATE, "b")))


class Numbers(unittest.TestCase):
    def test_stay_when_a_closure_follows_a_known_one(self):
        some = school(self, closures=["2026-05-07,2026-05-12,all,2026-01-09,Holidays", "2026-05-13,2026-05-13,mill,2026-05-12,Burst pipe"], lessons=4)
        found = plan.lessons(some, some.course("EN-A1-01"))
        self.assertEqual([(4, True), (6, True), (13, False), (18, True)], [(one.day.day, one.held) for one in found])
