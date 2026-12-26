import datetime
import unittest

from cairn.shared.dates import long_date, stamp


class Dates(unittest.TestCase):
    def test_long_date(self):
        self.assertEqual(long_date(datetime.date(2026, 3, 7)), "7 March 2026")

    def test_stamp(self):
        self.assertEqual(stamp(datetime.date(2026, 3, 7)), "2026-03-07T00:00:00Z")
