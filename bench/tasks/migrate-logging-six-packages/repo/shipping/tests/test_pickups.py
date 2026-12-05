"""Tests for shipping.pickups."""
import unittest

from shipping import pickups

RECORDS = [{'tracking': 'TRK-8213',
            'carrier': 'usps',
            'items': 6,
            'weight_grams': 13599,
            'leg': 'delivered',
            'zone': 'north'},
           {'tracking': 'TRK-9827',
            'carrier': 'gls',
            'items': 0,
            'weight_grams': 43700,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-3464',
            'carrier': 'usps',
            'items': 0,
            'weight_grams': 5000,
            'leg': 'booked',
            'zone': 'north'},
           {'tracking': 'TRK-8466',
            'carrier': 'usps',
            'items': 5,
            'weight_grams': 4025,
            'leg': 'transit',
            'zone': 'south'},
           {'tracking': 'TRK-5980',
            'carrier': 'dhl',
            'items': 7,
            'weight_grams': 24999,
            'leg': 'transit',
            'zone': 'south'},
           {'tracking': 'TRK-0659',
            'carrier': 'usps',
            'items': 2,
            'weight_grams': 20850,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-1614',
            'carrier': 'fedex',
            'items': 2,
            'weight_grams': 39850,
            'leg': 'returned',
            'zone': 'east'},
           {'tracking': 'TRK-7056',
            'carrier': 'fedex',
            'items': 8,
            'weight_grams': 16650,
            'leg': 'booked',
            'zone': 'north'},
           {'tracking': 'TRK-7235',
            'carrier': 'gls',
            'items': 7,
            'weight_grams': 12600,
            'leg': 'booked',
            'zone': 'east'},
           {'tracking': 'TRK-8792',
            'carrier': 'usps',
            'items': 3,
            'weight_grams': 16825,
            'leg': 'transit',
            'zone': 'south'}]


class PickupsTest(unittest.TestCase):
    def test_move_booked_to_transit_1(self):
        self.assertEqual(
            pickups.move_booked_to_transit(RECORDS[1:10], True),
            [],
        )

    def test_move_booked_to_transit_2(self):
        self.assertEqual(
            pickups.move_booked_to_transit(RECORDS[1:8], False),
            [{'carrier': 'usps',
              'items': 0,
              'leg': 'transit',
              'tracking': 'TRK-3464',
              'weight_grams': 5000,
              'zone': 'north'},
             {'carrier': 'fedex',
              'items': 8,
              'leg': 'transit',
              'tracking': 'TRK-7056',
              'weight_grams': 16650,
              'zone': 'north'}],
        )

    def test_rollup_by_carrier_1(self):
        self.assertEqual(
            pickups.rollup_by_carrier(RECORDS[3:9]),
            {'dhl': {'items': 7, 'weight_grams': 24999},
             'fedex': {'items': 10, 'weight_grams': 56500},
             'gls': {'items': 7, 'weight_grams': 12600},
             'usps': {'items': 7, 'weight_grams': 24875}},
        )

    def test_most_items_1(self):
        self.assertEqual(
            pickups.most_items(RECORDS[2:7], 3),
            ['TRK-5980', 'TRK-8466', 'TRK-0659'],
        )

    def test_carrier_summary_1(self):
        self.assertEqual(
            pickups.carrier_summary(RECORDS[0:9], 'usps'),
            {'average': 10868.5, 'count': 4},
        )

    def test_carrier_summary_2(self):
        self.assertEqual(
            pickups.carrier_summary(RECORDS[1:10], 'nobody'),
            {'average': 0, 'count': 0},
        )

    def test_flag_returned_1(self):
        self.assertEqual(
            pickups.flag_returned(RECORDS[2:8], 'ops', 'duplicate'),
            2,
        )

    def test_flag_returned_2(self):
        self.assertEqual(
            pickups.flag_returned(RECORDS[1:7], 'sam', 'customer request'),
            3,
        )


if __name__ == "__main__":
    unittest.main()
