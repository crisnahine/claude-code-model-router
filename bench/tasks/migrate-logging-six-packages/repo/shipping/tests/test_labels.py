"""Tests for shipping.labels."""
import unittest

from shipping import labels

RECORDS = [{'tracking': 'TRK-2667',
            'carrier': 'usps',
            'items': 7,
            'weight_grams': 700,
            'leg': 'transit',
            'zone': 'east'},
           {'tracking': 'TRK-2788',
            'carrier': 'ups',
            'items': 4,
            'weight_grams': 52925,
            'leg': 'delivered',
            'zone': 'east'},
           {'tracking': 'TRK-8948',
            'carrier': 'gls',
            'items': 8,
            'weight_grams': 29825,
            'leg': 'booked',
            'zone': 'east'},
           {'tracking': 'TRK-2976',
            'carrier': 'ups',
            'items': 0,
            'weight_grams': 13325,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-3711',
            'carrier': 'gls',
            'items': 5,
            'weight_grams': 42550,
            'leg': 'booked',
            'zone': 'south'},
           {'tracking': 'TRK-5098',
            'carrier': 'dhl',
            'items': 7,
            'weight_grams': 24300,
            'leg': 'booked',
            'zone': 'north'},
           {'tracking': 'TRK-4434',
            'carrier': 'ups',
            'items': 8,
            'weight_grams': 6200,
            'leg': 'transit',
            'zone': 'east'},
           {'tracking': 'TRK-5992',
            'carrier': 'gls',
            'items': 8,
            'weight_grams': 52225,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-7790',
            'carrier': 'dhl',
            'items': 1,
            'weight_grams': 14000,
            'leg': 'transit',
            'zone': 'north'},
           {'tracking': 'TRK-5942',
            'carrier': 'usps',
            'items': 3,
            'weight_grams': 17599,
            'leg': 'delivered',
            'zone': 'east'}]


class LabelsTest(unittest.TestCase):
    def test_over_items_1(self):
        self.assertEqual(
            labels.over_items(RECORDS[1:7], 5),
            ['TRK-8948', 'TRK-5098', 'TRK-4434'],
        )

    def test_over_items_2(self):
        self.assertEqual(
            labels.over_items(RECORDS[2:6], 9),
            [],
        )

    def test_set_weight_grams_1(self):
        self.assertEqual(
            labels.set_weight_grams(RECORDS[6], 'sam', 6300),
            {'carrier': 'ups',
             'items': 8,
             'leg': 'transit',
             'tracking': 'TRK-4434',
             'weight_grams': 6300,
             'zone': 'east'},
        )

    def test_set_weight_grams_2(self):
        self.assertEqual(
            labels.set_weight_grams(RECORDS[3], 'sam', 13325),
            {'carrier': 'ups',
             'items': 0,
             'leg': 'returned',
             'tracking': 'TRK-2976',
             'weight_grams': 13325,
             'zone': 'south'},
        )

    def test_parcel_problems_1(self):
        self.assertEqual(
            labels.parcel_problems({'tracking': 'TRK-3711', 'carrier': 'gls', 'items': -1, 'weight_grams': 42550, 'leg': 'unknown', 'zone': 'south'}),
            ['negative items', 'unknown leg'],
        )

    def test_rollup_by_carrier_1(self):
        self.assertEqual(
            labels.rollup_by_carrier(RECORDS[0:7]),
            {'dhl': {'items': 7, 'weight_grams': 24300},
             'gls': {'items': 13, 'weight_grams': 72375},
             'ups': {'items': 12, 'weight_grams': 72450},
             'usps': {'items': 7, 'weight_grams': 700}},
        )

    def test_zone_shares_1(self):
        self.assertEqual(
            labels.zone_shares(RECORDS[0:9]),
            {'east': 60, 'north': 16, 'south': 23},
        )

    def test_drop_returned_1(self):
        self.assertEqual(
            labels.drop_returned(RECORDS[1:5]),
            [{'carrier': 'ups',
              'items': 4,
              'leg': 'delivered',
              'tracking': 'TRK-2788',
              'weight_grams': 52925,
              'zone': 'east'},
             {'carrier': 'gls',
              'items': 8,
              'leg': 'booked',
              'tracking': 'TRK-8948',
              'weight_grams': 29825,
              'zone': 'east'},
             {'carrier': 'gls',
              'items': 5,
              'leg': 'booked',
              'tracking': 'TRK-3711',
              'weight_grams': 42550,
              'zone': 'south'}],
        )

    def test_drop_returned_2(self):
        self.assertEqual(
            labels.drop_returned(RECORDS[0:10]),
            [{'carrier': 'usps',
              'items': 7,
              'leg': 'transit',
              'tracking': 'TRK-2667',
              'weight_grams': 700,
              'zone': 'east'},
             {'carrier': 'ups',
              'items': 4,
              'leg': 'delivered',
              'tracking': 'TRK-2788',
              'weight_grams': 52925,
              'zone': 'east'},
             {'carrier': 'gls',
              'items': 8,
              'leg': 'booked',
              'tracking': 'TRK-8948',
              'weight_grams': 29825,
              'zone': 'east'},
             {'carrier': 'gls',
              'items': 5,
              'leg': 'booked',
              'tracking': 'TRK-3711',
              'weight_grams': 42550,
              'zone': 'south'},
             {'carrier': 'dhl',
              'items': 7,
              'leg': 'booked',
              'tracking': 'TRK-5098',
              'weight_grams': 24300,
              'zone': 'north'},
             {'carrier': 'ups',
              'items': 8,
              'leg': 'transit',
              'tracking': 'TRK-4434',
              'weight_grams': 6200,
              'zone': 'east'},
             {'carrier': 'dhl',
              'items': 1,
              'leg': 'transit',
              'tracking': 'TRK-7790',
              'weight_grams': 14000,
              'zone': 'north'},
             {'carrier': 'usps',
              'items': 3,
              'leg': 'delivered',
              'tracking': 'TRK-5942',
              'weight_grams': 17599,
              'zone': 'east'}],
        )


if __name__ == "__main__":
    unittest.main()
