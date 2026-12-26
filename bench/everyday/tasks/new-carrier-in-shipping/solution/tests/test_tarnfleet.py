import unittest
from datetime import date, datetime

from packroom import pickups, tracking
from packroom.quotes import Refused, offers, quote
from tests.helpers import lines, parcel, shipment

JANUARY = date(2027, 1, 18)


def cost(*args, **more):
    return lines(quote("tarnfleet", shipment(*args, **{"day": JANUARY, **more})))


class Freight(unittest.TestCase):
    def freight(self, *args):
        return cost(*args)["freight"]

    def test_the_example_of_the_card(self):
        got = cost("DE", "25980", parcel("4.2", (50, 40, 30)), parcel("3", (80, 40, 30)))
        self.assertEqual(got, {"freight": 2702, "remote": 750, "fuel": 328})
        self.assertEqual(sum(got.values()), 3780)

    def test_zones(self):
        for country, postcode, cents in (("NL", "5911 CT", 560), ("DK", "2100", 785), ("AT", "6020", 1040)):
            self.assertEqual(self.freight(country, postcode, parcel("5")), cents)

    def test_luxembourg_above_10_kg(self):
        self.assertEqual(self.freight("LU", "8010", parcel("10")), 695)
        self.assertEqual(self.freight("LU", "8010", parcel("10.1")), 1360)

    def test_volume_counts_above_60_cm(self):
        self.assertEqual(self.freight("NL", "5911 CT", parcel("2", (60, 60, 60))), 485)
        self.assertEqual(self.freight("NL", "5911 CT", parcel("2", (61, 40, 30))), 980)

    def test_above_the_last_row(self):
        self.assertEqual(self.freight("FR", "59800", parcel("9", (90, 50, 29))), 2740 + 2 * 110)

    def test_the_others_at_90_percent(self):
        self.assertEqual(self.freight("NL", "5911 CT", parcel("1"), parcel("1"), parcel("15")), 980 + 2 * 437)


class Surcharges(unittest.TestCase):
    def test_fuel_from_april(self):
        self.assertEqual(cost("AT", "6992", day=date(2027, 3, 31))["fuel"], 156)
        self.assertEqual(cost("AT", "6992", day=date(2027, 4, 1))["fuel"], 136)

    def test_texel_is_not_remote(self):
        self.assertNotIn("remote", cost("NL", "1794 AK"))

    def test_bulky_once_for_each_parcel(self):
        got = cost("NL", "5911 CT", parcel("5", (121, 61, 5)), parcel("5", (121, 5, 5)), parcel("5", (61, 61, 5)), parcel("5", (120, 60, 5)))
        self.assertEqual(got["bulky"], 3300)

    def test_options(self):
        two = parcel("1"), parcel("1")
        self.assertEqual(cost("BE", "9000", *two, options=("saturday", "signature")),
                         {"freight": 922, "fuel": 88, "saturday": 780, "signature": 135})

    def test_insurance(self):
        for value, cents in (("250", None), ("251", 200), ("1424", 822), ("5000", 3325)):
            got = cost("DE", "50674", value=value, options=("insurance", "signature"))
            self.assertEqual((got.get("insurance"), got.get("signature")), (cents, None))


class Limits(unittest.TestCase):
    def test_reasons(self):
        for reason, args, more in (
                ("date", ("DE", "50674"), {"day": date(2027, 1, 10)}),
                ("option", ("DE", "50674"), {"options": ("saturday",)}),
                ("contents", ("DE", "50674"), {"contents": ("battery",)}),
                ("contents", ("DE", "50674"), {"contents": ("aerosol",)}),
                ("weight", ("DE", "50674", parcel("31.501")), {}),
                ("weight", ("DK", "2100", parcel("20.1")), {}),
                ("size", ("DE", "50674", parcel("5", (176, 5, 5))), {}),
                ("size", ("DE", "50674", parcel("5", (120, 50, 41))), {}),
                ("value", ("DE", "50674"), {"options": ("insurance",), "value": "5001"})):
            with self.subTest(reason), self.assertRaises(Refused) as caught:
                cost(*args, **more)
            self.assertEqual(caught.exception.reason, reason)

    def test_built_in_batteries_travel(self):
        self.assertEqual(cost("DE", "50674", contents=("battery-installed",))["freight"], 690)


class Elsewhere(unittest.TestCase):
    def test_among_the_offers(self):
        got = offers(shipment("DE", "50674", parcel("4"), day=JANUARY))
        self.assertEqual([q.carrier for q in got], ["tarnfleet", "ostrevin", "halvorden"])

    def test_tracking(self):
        self.assertEqual(tracking.find("TF 0418 2200 97"), ("tarnfleet", "https://track.tarnfleet.example/p/TF0418220097"))

    def test_vans(self):
        self.assertEqual(pickups.next_pickup("tarnfleet", datetime(2027, 1, 15, 15, 31)), datetime(2027, 1, 16, 11, 15))


if __name__ == "__main__":
    unittest.main()
