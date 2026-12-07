"""Tests for shipping.routes."""
import unittest

from shipping import routes

RECORDS = [{'tracking': 'TRK-1423',
            'carrier': 'dhl',
            'items': 4,
            'weight_grams': 19200,
            'leg': 'booked',
            'zone': 'north'},
           {'tracking': 'TRK-3079',
            'carrier': 'usps',
            'items': 7,
            'weight_grams': 33100,
            'leg': 'delivered',
            'zone': 'south'},
           {'tracking': 'TRK-3059',
            'carrier': 'dhl',
            'items': 1,
            'weight_grams': 50700,
            'leg': 'returned',
            'zone': 'north'},
           {'tracking': 'TRK-9185',
            'carrier': 'fedex',
            'items': 9,
            'weight_grams': 34200,
            'leg': 'transit',
            'zone': 'north'},
           {'tracking': 'TRK-0826',
            'carrier': 'ups',
            'items': 1,
            'weight_grams': 45350,
            'leg': 'delivered',
            'zone': 'south'},
           {'tracking': 'TRK-6923',
            'carrier': 'dhl',
            'items': 0,
            'weight_grams': 49499,
            'leg': 'booked',
            'zone': 'east'},
           {'tracking': 'TRK-0272',
            'carrier': 'ups',
            'items': 4,
            'weight_grams': 37650,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-5941',
            'carrier': 'gls',
            'items': 5,
            'weight_grams': 16625,
            'leg': 'transit',
            'zone': 'south'},
           {'tracking': 'TRK-6642',
            'carrier': 'usps',
            'items': 0,
            'weight_grams': 27525,
            'leg': 'returned',
            'zone': 'south'},
           {'tracking': 'TRK-5293',
            'carrier': 'dhl',
            'items': 4,
            'weight_grams': 19699,
            'leg': 'returned',
            'zone': 'east'}]


class RoutesTest(unittest.TestCase):
    def test_move_transit_to_returned_1(self):
        self.assertEqual(
            routes.move_transit_to_returned(RECORDS[1:7], True),
            [],
        )

    def test_move_transit_to_returned_2(self):
        self.assertEqual(
            routes.move_transit_to_returned(RECORDS[1:7], False),
            [{'carrier': 'fedex',
              'items': 9,
              'leg': 'returned',
              'tracking': 'TRK-9185',
              'weight_grams': 34200,
              'zone': 'north'}],
        )

    def test_plan_retries_1(self):
        self.assertEqual(
            routes.plan_retries(RECORDS[2:8], 2),
            [['TRK-3059', 2],
             ['TRK-9185', 2],
             ['TRK-0826', 2],
             ['TRK-6923', 1],
             ['TRK-0272', 1],
             ['TRK-5941', 2]],
        )

    def test_plan_retries_2(self):
        self.assertEqual(
            routes.plan_retries(RECORDS[2:10], 2),
            [['TRK-3059', 2],
             ['TRK-9185', 2],
             ['TRK-0826', 2],
             ['TRK-6923', 1],
             ['TRK-0272', 1],
             ['TRK-5941', 2],
             ['TRK-6642', 1],
             ['TRK-5293', 1]],
        )

    def test_count_in_leg_1(self):
        self.assertEqual(
            routes.count_in_leg(RECORDS[0:10], 'transit'),
            2,
        )

    def test_rollup_by_carrier_1(self):
        self.assertEqual(
            routes.rollup_by_carrier(RECORDS[0:6]),
            {'dhl': {'items': 5, 'weight_grams': 119399},
             'fedex': {'items': 9, 'weight_grams': 34200},
             'ups': {'items': 1, 'weight_grams': 45350},
             'usps': {'items': 7, 'weight_grams': 33100}},
        )

    def test_most_items_1(self):
        self.assertEqual(
            routes.most_items(RECORDS[0:10], 1),
            ['TRK-9185'],
        )

    def test_cap_parcels_1(self):
        self.assertEqual(
            routes.cap_parcels(RECORDS[2:7], 7),
            [{'carrier': 'dhl',
              'items': 1,
              'leg': 'returned',
              'tracking': 'TRK-3059',
              'weight_grams': 50700,
              'zone': 'north'},
             {'carrier': 'ups',
              'items': 1,
              'leg': 'delivered',
              'tracking': 'TRK-0826',
              'weight_grams': 45350,
              'zone': 'south'},
             {'carrier': 'dhl',
              'items': 0,
              'leg': 'booked',
              'tracking': 'TRK-6923',
              'weight_grams': 49499,
              'zone': 'east'},
             {'carrier': 'ups',
              'items': 4,
              'leg': 'returned',
              'tracking': 'TRK-0272',
              'weight_grams': 37650,
              'zone': 'south'}],
        )

    def test_cap_parcels_2(self):
        self.assertEqual(
            routes.cap_parcels(RECORDS[3:7], 5),
            [{'carrier': 'ups',
              'items': 1,
              'leg': 'delivered',
              'tracking': 'TRK-0826',
              'weight_grams': 45350,
              'zone': 'south'},
             {'carrier': 'dhl',
              'items': 0,
              'leg': 'booked',
              'tracking': 'TRK-6923',
              'weight_grams': 49499,
              'zone': 'east'},
             {'carrier': 'ups',
              'items': 4,
              'leg': 'returned',
              'tracking': 'TRK-0272',
              'weight_grams': 37650,
              'zone': 'south'}],
        )


if __name__ == "__main__":
    unittest.main()
