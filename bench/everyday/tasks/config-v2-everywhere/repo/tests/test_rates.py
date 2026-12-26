import unittest
from decimal import Decimal

from jobs import rates


class RatesTest(unittest.TestCase):
    def setUp(self):
        self.rates = rates.load("development", environ={})

    def test_a_small_parcel_in_london(self):
        self.assertEqual(self.rates.quote("1.2", (20, 15, 10), "GB-LDN"),
                         {"currency": "GBP", "kg": Decimal("1.5"), "total": Decimal("5.10")})

    def test_a_large_light_parcel_pays_for_its_size(self):
        self.assertEqual(self.rates.chargeable_kg("2", (60, 50, 40)), Decimal("20"))

    def test_an_account_has_its_discount(self):
        plain = self.rates.quote("12", (30, 30, 30), "GB-SCT")["total"]
        self.assertLess(self.rates.quote("12", (30, 30, 30), "GB-SCT", account="10138")["total"], plain)
        self.assertEqual(self.rates.quote("12", (30, 30, 30), "GB-SCT", account="55555")["total"], plain)

    def test_extras_come_on_top(self):
        plain = self.rates.quote("3", (20, 20, 20), "BE")["total"]
        self.assertEqual(self.rates.quote("3", (20, 20, 20), "BE", ["Saturday"])["total"], plain + Decimal("6.50"))

    def test_an_unknown_zone(self):
        with self.assertRaises(rates.UnknownZone):
            self.rates.quote("1", (1, 1, 1), "XX")


if __name__ == "__main__":
    unittest.main()
