import unittest
from datetime import date

from packroom.quotes import Refused, quote
from tests.helpers import lines, parcel, shipment


class Prices(unittest.TestCase):
    def test_by_the_scale(self):
        for kilos, cents in (("0.4", 520), ("3", 520), ("3.001", 680), ("10", 680), ("23", 990)):
            with self.subTest(kilos):
                self.assertEqual(lines(quote("quickmere", shipment("NL", "5911 CT", parcel(kilos)))), {"freight": cents})

    def test_volume_does_not_count(self):
        got = quote("quickmere", shipment("NL", "5911 CT", parcel("2", (100, 90, 80))))
        self.assertEqual(got.total_cents, 520)

    def test_belgium_costs_more_for_each_parcel(self):
        got = quote("quickmere", shipment("BE", "9000", parcel("1"), parcel("4")))
        self.assertEqual(lines(got), {"freight": 520 + 680 + 2 * 175})

    def test_options(self):
        booked = shipment("NL", "8011 PL", parcel("1"), parcel("1"), options=("signature", "saturday"))
        self.assertEqual(lines(quote("quickmere", booked)), {"freight": 1040, "signature": 190, "saturday": 250})


class Limits(unittest.TestCase):
    def refused(self, *args, **more):
        with self.assertRaises(Refused) as caught:
            quote("quickmere", shipment(*args, **more))
        return caught.exception.reason

    def test_reasons(self):
        self.assertEqual(self.refused("DE", "50674"), "country")
        self.assertEqual(self.refused("BE", "9000", options=("saturday",)), "option")
        self.assertEqual(self.refused("NL", "5911 CT", options=("insurance",)), "option")
        self.assertEqual(self.refused("NL", "5911 CT", contents=("aerosol",)), "contents")
        self.assertEqual(self.refused("NL", "5911 CT", parcel("23.1")), "weight")
        self.assertEqual(self.refused("NL", "5911 CT", parcel("1", (101, 5, 5))), "size")
        self.assertEqual(self.refused("NL", "5911 CT", day=date(2027, 3, 1)), "date")

    def test_loose_batteries_are_fine(self):
        self.assertEqual(quote("quickmere", shipment("NL", "5911 CT", contents=("battery",))).total_cents, 520)


if __name__ == "__main__":
    unittest.main()
