"""Money, states and times: the values that an order is made of."""
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import fakes  # noqa: F401  puts the package on the path
from orders import money, states
from orders.clock import from_wall, shop_day, to_wall


class ToMinor(unittest.TestCase):
    def test_follows_the_exponent_of_the_currency(self):
        self.assertEqual(money.to_minor(Decimal("19.950"), "EUR"), 1995)
        self.assertEqual(money.to_minor(Decimal("2400.000"), "JPY"), 2400)
        self.assertEqual(money.to_minor(Decimal("4.500"), "KWD"), 4500)

    def test_refuses_more_decimals_than_the_currency_has(self):
        with self.assertRaises(ValueError):
            money.to_minor(Decimal("19.955"), "EUR")
        with self.assertRaises(ValueError):
            money.to_minor(Decimal("10.5"), "ISK")

    def test_refuses_an_unknown_currency(self):
        with self.assertRaises(ValueError):
            money.to_minor(Decimal("1"), "XXX")


class FromMinor(unittest.TestCase):
    def test_is_the_way_back(self):
        for currency in money.EXPONENTS:
            for minor in (0, 1, 7, 1995, 1234567):
                self.assertEqual(money.to_minor(money.from_minor(minor, currency), currency), minor)

    def test_show_has_the_decimals_of_the_currency(self):
        self.assertEqual(money.show(1990, "EUR"), "19.90")
        self.assertEqual(money.show(2400, "JPY"), "2400")
        self.assertEqual(money.show(4500, "KWD"), "4.500")


class Words(unittest.TestCase):
    def test_each_status_has_a_state_of_its_own(self):
        self.assertEqual(len(states.TO_STATUS), len(states.FROM_STATUS))

    def test_the_steps_know_every_state(self):
        self.assertEqual(set(states.STEPS), set(states.TO_STATUS))
        for targets in states.STEPS.values():
            self.assertLessEqual(targets, set(states.TO_STATUS))


class Steps(unittest.TestCase):
    def test_a_paid_order_can_be_packed(self):
        states.check_step("T0000001", "paid", "packing")

    def test_a_shipped_order_cannot_be_cancelled(self):
        with self.assertRaises(states.StepNotAllowed):
            states.check_step("T0000001", "shipped", "cancelled")

    def test_nothing_follows_the_end(self):
        for end in ("cancelled", "refunded"):
            self.assertEqual(states.STEPS[end], frozenset())


class Wall(unittest.TestCase):
    def test_winter_and_summer(self):
        self.assertEqual(to_wall(datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)), datetime(2026, 12, 1, 10, 0))
        self.assertEqual(to_wall(datetime(2026, 7, 1, 9, 0, tzinfo=timezone.utc)), datetime(2026, 7, 1, 11, 0))

    def test_there_and_back(self):
        moment = datetime(2026, 1, 1, 0, 30, tzinfo=timezone.utc)
        for days in range(0, 366, 5):
            later = moment + timedelta(days=days)
            self.assertEqual(from_wall(to_wall(later)), later)

    def test_the_hour_that_comes_twice_is_the_first_one(self):
        self.assertEqual(from_wall(datetime(2026, 10, 25, 2, 30)), datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc))


class ShopDay(unittest.TestCase):
    def test_a_day_in_march_has_23_hours(self):
        start, end = shop_day(date(2026, 3, 29))
        self.assertEqual(end - start, timedelta(hours=23))

    def test_a_day_starts_at_midnight_in_the_shop(self):
        self.assertEqual(shop_day(date(2026, 12, 1))[0], datetime(2026, 11, 30, 23, 0, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
