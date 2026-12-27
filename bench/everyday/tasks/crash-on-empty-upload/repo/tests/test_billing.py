import datetime
import unittest

from meterhouse import amounts, billing, consumption, periods
from meterhouse.periods import Month
from tests.support import WorldCase

NOVEMBER = Month(2026, 11)


class Billing(WorldCase):
    def setUp(self):
        super().setUp()
        for meter, read_on, value, replaced in (
                ("P-101", "2026-10-30", 1000000, 0), ("P-101", "2026-11-30", 1224200, 0),
                ("W-102", "2026-10-31", 418250, 0), ("W-102", "2026-11-17", 421900, 0), ("W-102", "2026-11-30", 1204, 1),
                ("P-103", "2026-11-30", 500000, 0)):
            self.store.save_reading(meter, read_on, value, replaced)
        self.store.save_tariff("mill", "power", "2026-07-01", 2874, 490)
        self.store.save_tariff("mill", "power", "2026-11-01", 2931, 490)
        self.store.save_tariff("mill", "power", "2026-11-15", 9999, 990)
        self.store.save_tariff("mill", "water", "2026-01-01", 20640, 315)
        self.store.move_in("mill", "1", "Orla Finch", "", "2021-05-01")
        self.store.move_in("mill", "2", "Milo Vance", "", "2026-11-30")

    def test_the_use_of_a_month(self):
        self.assertEqual(consumption.used(self.store, "P-101", NOVEMBER), 224200)
        self.assertEqual(consumption.used(self.store, "W-102", NOVEMBER), 4854)
        self.assertIsNone(consumption.used(self.store, "P-103", NOVEMBER))
        self.assertIsNone(consumption.used(self.store, "P-101", Month(2026, 12)))

    def test_a_bill(self):
        made = billing.bill(self.store, "mill", "1", NOVEMBER)
        self.assertEqual([line["amount"] for line in made["lines"]], [6571 + 490, 1002 + 315])
        self.assertEqual((made["total"], made["complete"]), (8378, True))

    def test_an_open_line(self):
        made = billing.bill(self.store, "mill", "2", NOVEMBER)
        self.assertEqual((made["tenant"], made["total"], made["complete"]), ("Milo Vance", 0, False))

    def test_who_has_the_unit_at_the_end_of_the_month(self):
        self.store.move_out(1, "2026-11-30")
        self.assertIsNone(billing.bill(self.store, "mill", "1", NOVEMBER))
        self.assertIsNone(billing.bill(self.store, "mill", "2", Month(2026, 10)))

    def test_half_a_cent_goes_up(self):
        self.assertEqual([amounts.cost(used, 5000) for used in (10, 29, 30, 50)], [1, 1, 2, 3])


class Amounts(unittest.TestCase):
    def test_parse(self):
        for text, places, mark, amount in (("12.5", 3, ".", 12500), ("0", 3, ".", 0), ("007.125", 3, ".", 7125), ("0,2931", 4, ",", 2931)):
            self.assertEqual(amounts.parse(text, places, mark), amount)

    def test_what_is_no_amount(self):
        for text in ("", "-1", "+1", "1.", ".5", "1,5", "1.2345", "1 000", "1e3", "1234567890", "\u0661"):
            with self.subTest(text), self.assertRaises(ValueError):
                amounts.parse(text, 3)

    def test_show(self):
        self.assertEqual([amounts.show(n, 2) for n in (0, 5, 120, -5, -1234)], ["0.00", "0.05", "1.20", "-0.05", "-12.34"])


class Periods(unittest.TestCase):
    def test_a_month(self):
        month = Month.parse("2028-02")
        self.assertEqual((month.first, month.last), (datetime.date(2028, 2, 1), datetime.date(2028, 2, 29)))
        self.assertEqual(str(Month(2026, 1).before()), "2025-12")
        self.assertLess(Month(2025, 12), Month(2026, 1))

    def test_what_is_no_month_or_day(self):
        for text in ("2026-13", "2026-00", "2026-1", "26-01", "2026-01-01", "0000-01"):
            with self.subTest(text), self.assertRaises(ValueError):
                Month.parse(text)
        for text in ("2026-02-29", "2026-2-1", "20260201", " 2026-02-01", "0000-01-01"):
            with self.subTest(text), self.assertRaises(ValueError):
                periods.day(text)
