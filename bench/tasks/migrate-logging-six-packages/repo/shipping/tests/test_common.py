"""Tests for shipping.common."""
import unittest

from shipping import common

RECORDS = [{'tracking': 'TRK-9552',
            'carrier': 'ups',
            'items': 2,
            'weight_grams': 48000,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-8413',
            'carrier': 'gls',
            'items': 4,
            'weight_grams': 27950,
            'leg': 'transit',
            'zone': 'north'},
           {'tracking': 'TRK-7434',
            'carrier': 'fedex',
            'items': 0,
            'weight_grams': 53599,
            'leg': 'delivered',
            'zone': 'east'},
           {'tracking': 'TRK-0419',
            'carrier': 'fedex',
            'items': 0,
            'weight_grams': 20299,
            'leg': 'booked',
            'zone': 'east'},
           {'tracking': 'TRK-3844',
            'carrier': 'dhl',
            'items': 8,
            'weight_grams': 2000,
            'leg': 'booked',
            'zone': 'north'},
           {'tracking': 'TRK-8328',
            'carrier': 'usps',
            'items': 1,
            'weight_grams': 3425,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-7310',
            'carrier': 'ups',
            'items': 9,
            'weight_grams': 55750,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-4355',
            'carrier': 'usps',
            'items': 2,
            'weight_grams': 425,
            'leg': 'transit',
            'zone': 'south'},
           {'tracking': 'TRK-4857',
            'carrier': 'dhl',
            'items': 3,
            'weight_grams': 53800,
            'leg': 'booked',
            'zone': 'east'},
           {'tracking': 'TRK-2716',
            'carrier': 'dhl',
            'items': 8,
            'weight_grams': 6850,
            'leg': 'transit',
            'zone': 'north'}]


class CommonTest(unittest.TestCase):
    def test_most_items_1(self):
        self.assertEqual(
            common.most_items(RECORDS[0:5], 3),
            ['TRK-3844', 'TRK-8413', 'TRK-9552'],
        )

    def test_count_by_leg_1(self):
        self.assertEqual(
            common.count_by_leg(RECORDS[1:7]),
            {'booked': 2, 'delivered': 1, 'returned': 2, 'transit': 1},
        )

    def test_count_by_leg_2(self):
        self.assertEqual(
            common.count_by_leg(RECORDS[3:8]),
            {'booked': 2, 'delivered': 0, 'returned': 2, 'transit': 1},
        )

    def test_total_by_zone_1(self):
        self.assertEqual(
            common.total_by_zone(RECORDS[1:5]),
            {'east': 73898, 'north': 29950},
        )

    def test_total_by_zone_2(self):
        self.assertEqual(
            common.total_by_zone(RECORDS[2:6]),
            {'east': 77323, 'north': 2000},
        )

    def test_review_leg_1(self):
        self.assertEqual(
            common.review_leg(RECORDS[3:7]),
            4,
        )

    def test_review_leg_2(self):
        self.assertEqual(
            common.review_leg(RECORDS[0:10]),
            9,
        )

    def test_over_items_1(self):
        self.assertEqual(
            common.over_items(RECORDS[2:10], 4),
            ['TRK-3844', 'TRK-7310', 'TRK-2716'],
        )

    def test_over_items_2(self):
        self.assertEqual(
            common.over_items(RECORDS[2:10], 9),
            [],
        )

    def test_by_weight_grams_1(self):
        self.assertEqual(
            common.by_weight_grams(RECORDS[2:9]),
            [{'carrier': 'ups',
              'items': 9,
              'leg': 'returned',
              'tracking': 'TRK-7310',
              'weight_grams': 55750,
              'zone': 'east'},
             {'carrier': 'dhl',
              'items': 3,
              'leg': 'booked',
              'tracking': 'TRK-4857',
              'weight_grams': 53800,
              'zone': 'east'},
             {'carrier': 'fedex',
              'items': 0,
              'leg': 'delivered',
              'tracking': 'TRK-7434',
              'weight_grams': 53599,
              'zone': 'east'},
             {'carrier': 'fedex',
              'items': 0,
              'leg': 'booked',
              'tracking': 'TRK-0419',
              'weight_grams': 20299,
              'zone': 'east'},
             {'carrier': 'usps',
              'items': 1,
              'leg': 'returned',
              'tracking': 'TRK-8328',
              'weight_grams': 3425,
              'zone': 'east'},
             {'carrier': 'dhl',
              'items': 8,
              'leg': 'booked',
              'tracking': 'TRK-3844',
              'weight_grams': 2000,
              'zone': 'north'},
             {'carrier': 'usps',
              'items': 2,
              'leg': 'transit',
              'tracking': 'TRK-4355',
              'weight_grams': 425,
              'zone': 'south'}],
        )


if __name__ == "__main__":
    unittest.main()
