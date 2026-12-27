import unittest
from datetime import date

from packroom.quotes import Refused, quote
from tests.helpers import lines, parcel, shipment


def cost(*args, **more):
    return lines(quote("ostrevin", shipment(*args, **more)))


class Freight(unittest.TestCase):
    def test_zones(self):
        for country, postcode, cents in (("NL", "5911 CT", 695), ("LU", "8010", 695), ("DE", "50674", 860), ("AT", "6020", 1185)):
            with self.subTest(country):
                self.assertEqual(cost(country, postcode, parcel("4"))["freight"], cents)

    def test_the_volume_can_weigh_more(self):
        # 60 x 40 x 30 cm are 14.4 kg
        self.assertEqual(cost("DE", "50674", parcel("4", (60, 40, 30)))["freight"], 1520)

    def test_above_the_last_row(self):
        # 100 x 50 x 40 cm are 40 kg, ten more than the table has
        self.assertEqual(cost("DE", "50674", parcel("12", (100, 50, 40)))["freight"], 2085 + 10 * 80)
        self.assertEqual(cost("FR", "59800", parcel("12", (100, 50, 41)))["freight"], 3095 + 11 * 115)


class Supplements(unittest.TestCase):
    def test_fuel_is_rounded_for_each_parcel(self):
        got = cost("NL", "5911 CT", parcel("1"), parcel("1"), parcel("1"))
        self.assertEqual(got, {"freight": 1830, "fuel": 3 * 75})  # 12.25% of 6.10 is 74.7 cents

    def test_fuel_of_the_day_of_collection(self):
        for day, cents in ((date(2026, 10, 31), 72), (date(2026, 11, 1), 75), (date(2027, 1, 4), 70)):
            self.assertEqual(cost("NL", "5911 CT", day=day)["fuel"], cents)

    def test_remote_areas(self):
        self.assertEqual(cost("NL", "1794 AK")["remote"], 980)
        self.assertEqual(cost("DE", "25980", parcel("1"), parcel("1"))["remote"], 1960)
        self.assertNotIn("remote", cost("NL", "1799 AA"))

    def test_insurance(self):
        self.assertEqual(cost("AT", "6020", value="700", options=("insurance",))["insurance"], 630)
        self.assertEqual(cost("AT", "6020", value="90", options=("insurance",))["insurance"], 350)


class Limits(unittest.TestCase):
    def refused(self, *args, **more):
        with self.assertRaises(Refused) as caught:
            quote("ostrevin", shipment(*args, **more))
        return caught.exception.reason

    def test_reasons(self):
        self.assertEqual(self.refused("DE", "50674", day=date(2027, 7, 1)), "date")
        self.assertEqual(self.refused("DE", "50674", options=("saturday",)), "option")
        self.assertEqual(self.refused("DE", "50674", contents=("battery",)), "contents")
        self.assertEqual(self.refused("DE", "50674", parcel("30.5")), "weight")
        self.assertEqual(self.refused("FR", "59800", parcel("26")), "weight")
        self.assertEqual(self.refused("DE", "50674", parcel("5", (161, 10, 10))), "size")
        self.assertEqual(self.refused("DE", "50674", parcel("5", (140, 60, 21))), "size")
        self.assertEqual(self.refused("DE", "50674", options=("insurance",), value="2501"), "value")

    def test_the_first_reason_counts(self):
        self.assertEqual(self.refused("DE", "50674", parcel("31"), contents=("aerosol",)), "contents")


if __name__ == "__main__":
    unittest.main()
