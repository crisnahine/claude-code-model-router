import datetime as dt
import unittest

from tollbook.errors import BillingError
from tollbook.periods import period, period_on

D = dt.date


class Periods(unittest.TestCase):
    def test_month(self):
        third = period(D(2026, 3, 12), "month", 3)
        self.assertEqual((third.first, third.last, third.length), (D(2026, 5, 12), D(2026, 6, 11), 31))

    def test_counts_from_the_anchor(self):
        starts = [period(D(2026, 1, 31), "month", n).first for n in range(1, 6)]
        self.assertEqual(starts, [D(2026, 1, 31), D(2026, 2, 28), D(2026, 3, 31), D(2026, 4, 30), D(2026, 5, 31)])

    def test_periods_follow_each_other(self):
        for anchor in (D(2025, 8, 29), D(2025, 8, 30), D(2025, 8, 31), D(2025, 8, 1)):
            for n in range(1, 30):
                self.assertEqual(period(anchor, "month", n).last + dt.timedelta(days=1),
                                 period(anchor, "month", n + 1).first)

    def test_year(self):
        second = period(D(2025, 5, 7), "year", 2)
        self.assertEqual((second.first, second.last, second.length), (D(2026, 5, 7), D(2027, 5, 6), 365))
        self.assertEqual(period(D(2024, 2, 29), "year", 2).first, D(2025, 2, 28))

    def test_days_from(self):
        one = period(D(2026, 3, 12), "month", 1)
        self.assertEqual(one.days_from(D(2026, 3, 12)), 31)
        self.assertEqual(one.days_from(D(2026, 4, 11)), 1)

    def test_period_on(self):
        for anchor in (D(2025, 1, 31), D(2025, 1, 15), D(2024, 2, 29)):
            for interval in ("month", "year"):
                for ahead in (0, 1, 27, 28, 29, 30, 31, 59, 60, 364, 365, 366, 700):
                    day = anchor + dt.timedelta(days=ahead)
                    self.assertIn(day, period_on(anchor, interval, day))

    def test_refuses(self):
        with self.assertRaises(BillingError):
            period(D(2026, 1, 1), "week", 1)
        with self.assertRaises(BillingError):
            period(D(2026, 1, 1), "month", 0)
        with self.assertRaises(BillingError):
            period_on(D(2026, 1, 1), "month", D(2025, 12, 31))


if __name__ == "__main__":
    unittest.main()
