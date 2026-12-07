"""Tests for shipping.rates."""
import unittest

from shipping import rates

RECORDS = [{'tracking': 'TRK-2097',
            'carrier': 'gls',
            'items': 3,
            'weight_grams': 16599,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-9418',
            'carrier': 'gls',
            'items': 6,
            'weight_grams': 16425,
            'leg': 'transit',
            'zone': 'south'},
           {'tracking': 'TRK-5122',
            'carrier': 'dhl',
            'items': 9,
            'weight_grams': 20100,
            'leg': 'booked',
            'zone': 'south'},
           {'tracking': 'TRK-3649',
            'carrier': 'ups',
            'items': 2,
            'weight_grams': 1000,
            'leg': 'delivered',
            'zone': 'north'},
           {'tracking': 'TRK-7719',
            'carrier': 'usps',
            'items': 8,
            'weight_grams': 12325,
            'leg': 'delivered',
            'zone': 'east'},
           {'tracking': 'TRK-6248',
            'carrier': 'fedex',
            'items': 7,
            'weight_grams': 24125,
            'leg': 'booked',
            'zone': 'north'},
           {'tracking': 'TRK-6605',
            'carrier': 'usps',
            'items': 1,
            'weight_grams': 40025,
            'leg': 'delivered',
            'zone': 'east'},
           {'tracking': 'TRK-7934',
            'carrier': 'usps',
            'items': 5,
            'weight_grams': 29650,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-6705',
            'carrier': 'ups',
            'items': 3,
            'weight_grams': 5425,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-4633',
            'carrier': 'ups',
            'items': 7,
            'weight_grams': 44599,
            'leg': 'booked',
            'zone': 'north'}]


class RatesTest(unittest.TestCase):
    def test_flag_returned_1(self):
        self.assertEqual(
            rates.flag_returned(RECORDS[0:9], 'lee', 'duplicate'),
            3,
        )

    def test_flag_returned_2(self):
        self.assertEqual(
            rates.flag_returned(RECORDS[0:10], 'sam', 'fraud check'),
            3,
        )

    def test_zone_shares_1(self):
        self.assertEqual(
            rates.zone_shares(RECORDS[2:7]),
            {'east': 53, 'north': 25, 'south': 20},
        )

    def test_scale_weight_grams_1(self):
        self.assertEqual(
            rates.scale_weight_grams(RECORDS[3:8], 105),
            [1050, 12941, 25331, 42026, 31133],
        )

    def test_scale_weight_grams_2(self):
        self.assertEqual(
            rates.scale_weight_grams(RECORDS[0:6], 110),
            [18259, 18068, 22110, 1100, 13558, 26538],
        )

    def test_review_leg_1(self):
        self.assertEqual(
            rates.review_leg(RECORDS[0:10]),
            7,
        )

    def test_review_leg_2(self):
        self.assertEqual(
            rates.review_leg(RECORDS[1:9]),
            5,
        )

    def test_trackings_by_carrier_1(self):
        self.assertEqual(
            rates.trackings_by_carrier(RECORDS[3:9]),
            {'fedex': ['TRK-6248'],
             'ups': ['TRK-3649', 'TRK-6705'],
             'usps': ['TRK-7719', 'TRK-6605', 'TRK-7934']},
        )


if __name__ == "__main__":
    unittest.main()
