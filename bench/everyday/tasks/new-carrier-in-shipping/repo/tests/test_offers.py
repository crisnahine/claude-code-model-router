import unittest

from packroom import quotes
from tests.helpers import parcel, shipment


class Offers(unittest.TestCase):
    def test_the_cheapest_first(self):
        got = quotes.offers(shipment("NL", "5911 CT", parcel("4")))
        self.assertEqual([(q.carrier, q.total_cents) for q in got], [("quickmere", 680), ("ostrevin", 780), ("halvorden", 3078)])

    def test_only_those_that_take_it(self):
        got = quotes.offers(shipment("AT", "6020", parcel("4")))
        self.assertEqual([q.carrier for q in got], ["ostrevin"])

    def test_nobody(self):
        heavy = shipment("DK", "2100", parcel("60"))
        self.assertEqual(quotes.offers(heavy), [])
        why = quotes.refusals(heavy)
        self.assertEqual((why["ostrevin"], why["halvorden"], why["quickmere"]), ("weight", "country", "country"))

    def test_free_lines_are_left_out(self):
        got = quotes.quote("halvorden", shipment("NL", "5911 CT", parcel("4")))
        self.assertEqual([line.code for line in got.lines], ["freight", "fuel"])

    def test_as_the_office_reads_it(self):
        got = quotes.quote("ostrevin", shipment("NL", "1794 AK", parcel("1"), options=("signature",)))
        self.assertEqual(got.as_dict(), {"carrier": "ostrevin", "total": "18.45",
                                         "lines": {"freight": "6.10", "remote": "9.80", "fuel": "0.75", "signature": "1.80"}})

    def test_unknown_carrier(self):
        with self.assertRaises(LookupError):
            quotes.quote("pigeon", shipment("NL", "5911 CT"))


if __name__ == "__main__":
    unittest.main()
