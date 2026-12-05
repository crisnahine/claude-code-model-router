"""Tests for shipping.returns."""
import unittest

from shipping import returns

RECORDS = [{'tracking': 'TRK-8906',
            'carrier': 'gls',
            'items': 0,
            'weight_grams': 21550,
            'leg': 'delivered',
            'zone': 'south'},
           {'tracking': 'TRK-4703',
            'carrier': 'fedex',
            'items': 7,
            'weight_grams': 33125,
            'leg': 'returned',
            'zone': 'north'},
           {'tracking': 'TRK-5082',
            'carrier': 'usps',
            'items': 6,
            'weight_grams': 48199,
            'leg': 'booked',
            'zone': 'east'},
           {'tracking': 'TRK-5346',
            'carrier': 'gls',
            'items': 0,
            'weight_grams': 2925,
            'leg': 'transit',
            'zone': 'north'},
           {'tracking': 'TRK-6679',
            'carrier': 'gls',
            'items': 2,
            'weight_grams': 44299,
            'leg': 'delivered',
            'zone': 'east'},
           {'tracking': 'TRK-2865',
            'carrier': 'ups',
            'items': 0,
            'weight_grams': 55399,
            'leg': 'booked',
            'zone': 'south'},
           {'tracking': 'TRK-5920',
            'carrier': 'gls',
            'items': 7,
            'weight_grams': 32499,
            'leg': 'returned',
            'zone': 'north'},
           {'tracking': 'TRK-4258',
            'carrier': 'fedex',
            'items': 0,
            'weight_grams': 25899,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-6973',
            'carrier': 'gls',
            'items': 7,
            'weight_grams': 19550,
            'leg': 'transit',
            'zone': 'north'},
           {'tracking': 'TRK-0026',
            'carrier': 'usps',
            'items': 7,
            'weight_grams': 39450,
            'leg': 'delivered',
            'zone': 'south'}]


class ReturnsTest(unittest.TestCase):
    def test_page_of_parcels_1(self):
        self.assertEqual(
            returns.page_of_parcels(RECORDS[1:8], 2, 2),
            {'items': ['TRK-5346', 'TRK-6679'], 'more': True},
        )

    def test_set_weight_grams_1(self):
        self.assertEqual(
            returns.set_weight_grams(RECORDS[7], 'batch', 26399),
            {'carrier': 'fedex',
             'items': 0,
             'leg': 'returned',
             'tracking': 'TRK-4258',
             'weight_grams': 26399,
             'zone': 'south'},
        )

    def test_set_weight_grams_2(self):
        self.assertEqual(
            returns.set_weight_grams(RECORDS[4], 'batch', 44299),
            {'carrier': 'gls',
             'items': 2,
             'leg': 'delivered',
             'tracking': 'TRK-6679',
             'weight_grams': 44299,
             'zone': 'east'},
        )

    def test_trackings_by_carrier_1(self):
        self.assertEqual(
            returns.trackings_by_carrier(RECORDS[1:9]),
            {'fedex': ['TRK-4703', 'TRK-4258'],
             'gls': ['TRK-5346', 'TRK-6679', 'TRK-5920', 'TRK-6973'],
             'ups': ['TRK-2865'],
             'usps': ['TRK-5082']},
        )

    def test_parcel_problems_1(self):
        self.assertEqual(
            returns.parcel_problems({'tracking': 'TRK-5082', 'carrier': 'usps', 'items': 6, 'weight_grams': 48199, 'leg': 'booked', 'zone': 'east'}),
            [],
        )

    def test_find_parcel_1(self):
        self.assertEqual(
            returns.find_parcel(RECORDS[0:6], 'TRK-8906'),
            {'carrier': 'gls',
             'items': 0,
             'leg': 'delivered',
             'tracking': 'TRK-8906',
             'weight_grams': 21550,
             'zone': 'south'},
        )

    def test_find_parcel_2(self):
        self.assertEqual(
            returns.find_parcel(RECORDS[1:9], 'TRK-0000'),
            None,
        )

    def test_tracking_range_1(self):
        self.assertEqual(
            returns.tracking_range(RECORDS[3:9]),
            {'first': 'TRK-2865', 'last': 'TRK-6973'},
        )

    def test_tracking_range_2(self):
        self.assertEqual(
            returns.tracking_range([]),
            {},
        )


if __name__ == "__main__":
    unittest.main()
