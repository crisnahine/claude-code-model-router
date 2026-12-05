"""Tests for shipping.manifests."""
import unittest

from shipping import manifests

RECORDS = [{'tracking': 'TRK-5536',
            'carrier': 'dhl',
            'items': 0,
            'weight_grams': 46000,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-0444',
            'carrier': 'fedex',
            'items': 7,
            'weight_grams': 16999,
            'leg': 'transit',
            'zone': 'north'},
           {'tracking': 'TRK-2801',
            'carrier': 'fedex',
            'items': 6,
            'weight_grams': 1700,
            'leg': 'delivered',
            'zone': 'north'},
           {'tracking': 'TRK-0056',
            'carrier': 'fedex',
            'items': 7,
            'weight_grams': 899,
            'leg': 'booked',
            'zone': 'south'},
           {'tracking': 'TRK-0462',
            'carrier': 'gls',
            'items': 7,
            'weight_grams': 47550,
            'leg': 'transit',
            'zone': 'north'},
           {'tracking': 'TRK-4112',
            'carrier': 'ups',
            'items': 7,
            'weight_grams': 39850,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-1389',
            'carrier': 'fedex',
            'items': 3,
            'weight_grams': 10050,
            'leg': 'delivered',
            'zone': 'south'},
           {'tracking': 'TRK-8090',
            'carrier': 'gls',
            'items': 8,
            'weight_grams': 42299,
            'leg': 'delivered',
            'zone': 'north'},
           {'tracking': 'TRK-9823',
            'carrier': 'gls',
            'items': 9,
            'weight_grams': 31199,
            'leg': 'booked',
            'zone': 'south'},
           {'tracking': 'TRK-1562',
            'carrier': 'usps',
            'items': 4,
            'weight_grams': 9000,
            'leg': 'returned',
            'zone': 'north'}]


class ManifestsTest(unittest.TestCase):
    def test_page_of_parcels_1(self):
        self.assertEqual(
            manifests.page_of_parcels(RECORDS[2:6], 1, 3),
            {'items': ['TRK-2801', 'TRK-0056', 'TRK-0462'], 'more': True},
        )

    def test_parse_items_1(self):
        self.assertEqual(
            manifests.parse_items(['08', '12', '2.5', ' 7 ', 'ten']),
            [8, 12, 7],
        )

    def test_parse_items_2(self):
        self.assertEqual(
            manifests.parse_items([' 7 ', '2.5', '', 'ten', '3']),
            [7, 3],
        )

    def test_trackings_by_carrier_1(self):
        self.assertEqual(
            manifests.trackings_by_carrier(RECORDS[0:6]),
            {'dhl': ['TRK-5536'],
             'fedex': ['TRK-0444', 'TRK-2801', 'TRK-0056'],
             'gls': ['TRK-0462'],
             'ups': ['TRK-4112']},
        )

    def test_find_parcel_1(self):
        self.assertEqual(
            manifests.find_parcel(RECORDS[3:8], 'TRK-1389'),
            {'carrier': 'fedex',
             'items': 3,
             'leg': 'delivered',
             'tracking': 'TRK-1389',
             'weight_grams': 10050,
             'zone': 'south'},
        )

    def test_find_parcel_2(self):
        self.assertEqual(
            manifests.find_parcel(RECORDS[0:4], 'TRK-0000'),
            None,
        )

    def test_keep_allowed_zone_1(self):
        self.assertEqual(
            manifests.keep_allowed_zone(RECORDS[3:9], ['east', 'north']),
            [{'carrier': 'gls',
              'items': 7,
              'leg': 'transit',
              'tracking': 'TRK-0462',
              'weight_grams': 47550,
              'zone': 'north'},
             {'carrier': 'gls',
              'items': 8,
              'leg': 'delivered',
              'tracking': 'TRK-8090',
              'weight_grams': 42299,
              'zone': 'north'}],
        )

    def test_keep_allowed_zone_2(self):
        self.assertEqual(
            manifests.keep_allowed_zone(RECORDS[3:7], ['south', 'north']),
            [{'carrier': 'fedex',
              'items': 7,
              'leg': 'booked',
              'tracking': 'TRK-0056',
              'weight_grams': 899,
              'zone': 'south'},
             {'carrier': 'gls',
              'items': 7,
              'leg': 'transit',
              'tracking': 'TRK-0462',
              'weight_grams': 47550,
              'zone': 'north'},
             {'carrier': 'ups',
              'items': 7,
              'leg': 'returned',
              'tracking': 'TRK-4112',
              'weight_grams': 39850,
              'zone': 'south'},
             {'carrier': 'fedex',
              'items': 3,
              'leg': 'delivered',
              'tracking': 'TRK-1389',
              'weight_grams': 10050,
              'zone': 'south'}],
        )

    def test_parcel_problems_1(self):
        self.assertEqual(
            manifests.parcel_problems({'tracking': 'TRK-5536', 'carrier': 'dhl', 'items': -1, 'weight_grams': 46000, 'leg': 'unknown', 'zone': 'south'}),
            ['negative items', 'unknown leg'],
        )


if __name__ == "__main__":
    unittest.main()
