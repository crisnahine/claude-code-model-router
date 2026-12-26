import datetime
import unittest

from hirebook.services import pricing

D = datetime.date


class Pricing(unittest.TestCase):
    def test_both_ends_count(self):
        self.assertEqual(pricing.days_of(D(2026, 3, 2), D(2026, 3, 2)), 1)
        self.assertEqual(pricing.days_of(D(2026, 2, 27), D(2026, 3, 2)), 4)
        with self.assertRaises(ValueError):
            pricing.days_of(D(2026, 3, 2), D(2026, 3, 1))

    def test_a_week_costs_six_days(self):
        self.assertEqual([pricing.billable_days(n) for n in (1, 6, 7, 8, 14, 20)], [1, 6, 6, 7, 12, 18])

    def test_the_waiver_rounds_half_up(self):
        self.assertEqual(pricing.damage_waiver(1004), 120)
        self.assertEqual(pricing.damage_waiver(1005, percent=10), 101)

    def test_a_quote(self):
        lines, total = pricing.quote([("Mini digger", 9500), ("Trench plate", 1200)], D(2026, 3, 2), D(2026, 3, 8))
        self.assertEqual(lines, [("Mini digger", 57000), ("Trench plate", 7200), ("Damage waiver", 7704)])
        self.assertEqual(total, 71904)


if __name__ == "__main__":
    unittest.main()
