"""Tests for inventory.receiving."""
import unittest

from inventory import receiving

RECORDS = [{'sku': 'ITM-5541',
            'warehouse': 'dover',
            'units': 9,
            'cost_cents': 9699,
            'condition': 'lost',
            'bin': 'a1'},
           {'sku': 'ITM-8054',
            'warehouse': 'tampa',
            'units': 1,
            'cost_cents': 4225,
            'condition': 'ok',
            'bin': 'b2'},
           {'sku': 'ITM-7104',
            'warehouse': 'dover',
            'units': 1,
            'cost_cents': 34400,
            'condition': 'held',
            'bin': 'b2'},
           {'sku': 'ITM-0437',
            'warehouse': 'akron',
            'units': 2,
            'cost_cents': 56950,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-3250',
            'warehouse': 'dover',
            'units': 7,
            'cost_cents': 17199,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-8561',
            'warehouse': 'dover',
            'units': 6,
            'cost_cents': 37425,
            'condition': 'ok',
            'bin': 'a1'},
           {'sku': 'ITM-8968',
            'warehouse': 'boise',
            'units': 7,
            'cost_cents': 30825,
            'condition': 'ok',
            'bin': 'c3'},
           {'sku': 'ITM-6796',
            'warehouse': 'reno',
            'units': 3,
            'cost_cents': 37125,
            'condition': 'damaged',
            'bin': 'a1'},
           {'sku': 'ITM-1148',
            'warehouse': 'dover',
            'units': 7,
            'cost_cents': 24400,
            'condition': 'lost',
            'bin': 'b2'},
           {'sku': 'ITM-3544',
            'warehouse': 'dover',
            'units': 9,
            'cost_cents': 54525,
            'condition': 'damaged',
            'bin': 'b2'}]


class ReceivingTest(unittest.TestCase):
    def test_keep_allowed_bin_1(self):
        self.assertEqual(
            receiving.keep_allowed_bin(RECORDS[2:7], ['b2', 'a1']),
            [{'bin': 'b2',
              'condition': 'held',
              'cost_cents': 34400,
              'sku': 'ITM-7104',
              'units': 1,
              'warehouse': 'dover'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 56950,
              'sku': 'ITM-0437',
              'units': 2,
              'warehouse': 'akron'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 17199,
              'sku': 'ITM-3250',
              'units': 7,
              'warehouse': 'dover'},
             {'bin': 'a1',
              'condition': 'ok',
              'cost_cents': 37425,
              'sku': 'ITM-8561',
              'units': 6,
              'warehouse': 'dover'}],
        )

    def test_keep_allowed_bin_2(self):
        self.assertEqual(
            receiving.keep_allowed_bin(RECORDS[1:6], ['c3', 'b2']),
            [{'bin': 'b2',
              'condition': 'ok',
              'cost_cents': 4225,
              'sku': 'ITM-8054',
              'units': 1,
              'warehouse': 'tampa'},
             {'bin': 'b2',
              'condition': 'held',
              'cost_cents': 34400,
              'sku': 'ITM-7104',
              'units': 1,
              'warehouse': 'dover'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 56950,
              'sku': 'ITM-0437',
              'units': 2,
              'warehouse': 'akron'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 17199,
              'sku': 'ITM-3250',
              'units': 7,
              'warehouse': 'dover'}],
        )

    def test_count_in_condition_1(self):
        self.assertEqual(
            receiving.count_in_condition(RECORDS[0:5], 'lost'),
            1,
        )

    def test_move_held_to_lost_1(self):
        self.assertEqual(
            receiving.move_held_to_lost(RECORDS[3:10], True),
            [],
        )

    def test_move_held_to_lost_2(self):
        self.assertEqual(
            receiving.move_held_to_lost(RECORDS[2:8], False),
            [{'bin': 'b2',
              'condition': 'lost',
              'cost_cents': 34400,
              'sku': 'ITM-7104',
              'units': 1,
              'warehouse': 'dover'}],
        )

    def test_item_problems_1(self):
        self.assertEqual(
            receiving.item_problems({'sku': 'ITM-3250', 'warehouse': 'dover', 'units': 7, 'cost_cents': 17199, 'condition': 'damaged', 'bin': 'b2'}),
            [],
        )

    def test_by_cost_cents_1(self):
        self.assertEqual(
            receiving.by_cost_cents(RECORDS[3:8]),
            [{'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 56950,
              'sku': 'ITM-0437',
              'units': 2,
              'warehouse': 'akron'},
             {'bin': 'a1',
              'condition': 'ok',
              'cost_cents': 37425,
              'sku': 'ITM-8561',
              'units': 6,
              'warehouse': 'dover'},
             {'bin': 'a1',
              'condition': 'damaged',
              'cost_cents': 37125,
              'sku': 'ITM-6796',
              'units': 3,
              'warehouse': 'reno'},
             {'bin': 'c3',
              'condition': 'ok',
              'cost_cents': 30825,
              'sku': 'ITM-8968',
              'units': 7,
              'warehouse': 'boise'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 17199,
              'sku': 'ITM-3250',
              'units': 7,
              'warehouse': 'dover'}],
        )

    def test_parse_units_1(self):
        self.assertEqual(
            receiving.parse_units(['x1', ' 7 ', 'ten', '2.5', '08']),
            [7, 8],
        )

    def test_parse_units_2(self):
        self.assertEqual(
            receiving.parse_units([' 7 ', '', '12', '-4', '08']),
            [7, 12, -4, 8],
        )


if __name__ == "__main__":
    unittest.main()
