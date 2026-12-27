import datetime as dt
import unittest

from tests.helpers import CATALOG, account, entry
from tollbook.journal import parse
from tollbook.periods import period
from tollbook.timeline import Timeline

START = entry("2026-03-02T09:00:00Z", "start", plan="team", seats=4)


def timeline(*journal):
    return Timeline(parse(account(START, *journal), CATALOG), CATALOG)


def sold(changes):
    return [(c.day.isoformat(), c.before.sold(), c.after.sold()) for c in changes]


class WhatStands(unittest.TestCase):
    def test_on(self):
        found = timeline(entry("2026-03-20T09:00:00Z", "coupon", percent=15),
                         entry("2026-04-01T09:00:00Z", "addon", addon="sandbox"),
                         entry("2026-04-09T09:00:00Z", "coupon_end"))
        self.assertFalse(found.on(dt.date(2026, 3, 1)).active)
        self.assertEqual(found.on(dt.date(2026, 3, 19)).percent, 0)
        self.assertEqual(found.on(dt.date(2026, 3, 20)).percent, 15)
        self.assertEqual(found.on(dt.date(2026, 4, 9)).addons, {"sandbox"})
        self.assertEqual(found.on(dt.date(2027, 1, 1)).percent, 0)

    def test_minimum_seats(self):
        found = timeline(entry("2026-03-20T09:00:00Z", "change", plan="business", seats=4))
        self.assertEqual(found.on(dt.date(2026, 3, 20)).seats, 5)

    def test_a_cancelled_day_is_still_the_customers(self):
        found = timeline(entry("2026-03-20T09:00:00Z", "cancel"))
        self.assertTrue(found.on(dt.date(2026, 3, 20)).active)
        self.assertFalse(found.on(dt.date(2026, 3, 21)).active)


class Changes(unittest.TestCase):
    first = period(dt.date(2026, 3, 2), "month", 1)

    def test_one_a_day(self):
        found = timeline(entry("2026-03-10T09:00:00Z", "change", plan="business", seats=9),
                         entry("2026-03-10T09:05:00Z", "change", plan="business", seats=6),
                         entry("2026-03-15T09:00:00Z", "change", plan="starter", seats=6),
                         entry("2026-03-15T15:00:00Z", "change", plan="business", seats=6),
                         entry("2026-03-31T15:00:00Z", "change", plan="team", seats=6))
        self.assertEqual(sold(found.changes(self.first)), [
            ("2026-03-10", ("team", 4), ("business", 6)), ("2026-03-31", ("business", 6), ("team", 6))])

    def test_not_on_the_first_day(self):
        found = timeline(entry("2026-03-02T19:00:00Z", "change", plan="business", seats=9),
                         entry("2026-04-02T19:00:00Z", "change", plan="team", seats=9))
        self.assertEqual(found.changes(self.first), [])
        self.assertEqual(found.changes(period(dt.date(2026, 3, 2), "month", 2)), [])

    def test_coupons_and_add_ons_change_nothing(self):
        found = timeline(entry("2026-03-10T09:00:00Z", "coupon", percent=30),
                         entry("2026-03-11T09:00:00Z", "addon", addon="handbooks"))
        self.assertEqual(found.changes(self.first), [])


if __name__ == "__main__":
    unittest.main()
