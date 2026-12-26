import unittest
from datetime import datetime

from packroom import pickups, tracking


def van(code, text):
    return f"{pickups.next_pickup(code, datetime.fromisoformat(text)):%a %d %b %H:%M}"


class NextVan(unittest.TestCase):
    def test_the_same_day(self):
        self.assertEqual(van("ostrevin", "2026-11-19T09:00"), "Thu 19 Nov 16:45")

    def test_half_an_hour_before(self):
        self.assertEqual(van("quickmere", "2026-11-19T17:45"), "Thu 19 Nov 18:15")
        self.assertEqual(van("quickmere", "2026-11-19T17:46"), "Fri 20 Nov 18:15")

    def test_days_without_a_van(self):
        self.assertEqual(van("halvorden", "2026-11-19T09:00"), "Fri 20 Nov 09:45")
        self.assertEqual(van("quickmere", "2026-11-21T12:15"), "Mon 23 Nov 18:15")

    def test_holidays(self):
        self.assertEqual(van("quickmere", "2026-12-24T18:00"), "Mon 28 Dec 18:15")
        self.assertEqual(van("ostrevin", "2026-12-31T17:00"), "Mon 04 Jan 16:45")

    def test_unknown_carrier(self):
        with self.assertRaises(LookupError):
            van("pigeon", "2026-11-19T09:00")


class Find(unittest.TestCase):
    def test_each_carrier(self):
        for number, code, link in (
                ("QMVE00417725", "quickmere", "https://quickmere.example/where/QMVE00417725"),
                ("OV44170098213", "ostrevin", "https://www.ostrevin.example/suivi?n=OV44170098213"),
                ("2611HF004518", "halvorden", "https://portal.halvorden.example/shipment/2611HF004518")):
            with self.subTest(code):
                self.assertEqual(tracking.find(number), (code, link))

    def test_as_it_stands_on_the_label(self):
        self.assertEqual(tracking.find("OV 4417 0098 21 3")[0], "ostrevin")
        self.assertEqual(tracking.find("qm-ve 0041.7725")[0], "quickmere")

    def test_numbers_of_nobody(self):
        for number in ("OV4417009821", "OV441700982134", "XQMVE00417725", ""):
            with self.subTest(number), self.assertRaises(LookupError):
                tracking.find(number)


if __name__ == "__main__":
    unittest.main()
