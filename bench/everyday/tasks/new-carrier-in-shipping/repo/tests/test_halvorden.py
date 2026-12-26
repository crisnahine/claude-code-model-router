import unittest
from datetime import date

from packroom.quotes import Refused, quote
from tests.helpers import lines, parcel, shipment


class Prices(unittest.TestCase):
    def cost(self, *args, **more):
        return lines(quote("halvorden", shipment(*args, **more)))

    def test_the_minimum(self):
        self.assertEqual(self.cost("NL", "5911 CT", parcel("12")), {"freight": 2850, "fuel": 228})

    def test_one_price_for_all_pieces(self):
        # 95 kg on the scale, and 2 x 40 kg by the volume
        got = self.cost("DE", "50674", parcel("50", (60, 50, 40)), parcel("45", (60, 50, 40)))
        self.assertEqual(got["freight"], 3450)
        got = self.cost("DE", "50674", parcel("150", (60, 50, 40)), parcel("45.5", (60, 50, 40)))
        self.assertEqual(got["freight"], 20 * 270)

    def test_volume_of_a_pallet(self):
        # 120 x 80 x 90 cm are 288 kg
        self.assertEqual(self.cost("BE", "2140", parcel("140", (120, 80, 90)))["freight"], 29 * 240)

    def test_long_pieces_and_islands(self):
        got = self.cost("NL", "9163 GN", parcel("20", (250, 10, 10)), parcel("20", (241, 10, 10)), parcel("5"))
        self.assertEqual(got, {"freight": 2850, "remote": 4200, "bulky": 3700, "fuel": 228})

    def test_a_signature_costs_nothing(self):
        self.assertNotIn("signature", self.cost("NL", "5911 CT", options=("signature",)))

    def test_refusals(self):
        for reason, args, more in (("date", ("NL", "5911 CT"), {"day": date(2026, 8, 31)}), ("country", ("FR", "59800"), {}),
                                   ("contents", ("NL", "5911 CT"), {"contents": ("battery",)}),
                                   ("size", ("NL", "5911 CT", parcel("20", (301, 10, 10))), {})):
            with self.subTest(reason), self.assertRaises(Refused) as caught:
                quote("halvorden", shipment(*args, **more))
            self.assertEqual(caught.exception.reason, reason)


if __name__ == "__main__":
    unittest.main()
