"""Tests for inventory.picking."""
import unittest

from inventory import picking

RECORDS = [{'sku': 'ITM-0544',
            'warehouse': 'tampa',
            'units': 1,
            'cost_cents': 1200,
            'condition': 'ok',
            'bin': 'b2'},
           {'sku': 'ITM-7286',
            'warehouse': 'akron',
            'units': 8,
            'cost_cents': 49600,
            'condition': 'lost',
            'bin': 'b2'},
           {'sku': 'ITM-3679',
            'warehouse': 'dover',
            'units': 0,
            'cost_cents': 51825,
            'condition': 'held',
            'bin': 'b2'},
           {'sku': 'ITM-6178',
            'warehouse': 'boise',
            'units': 0,
            'cost_cents': 49499,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-6502',
            'warehouse': 'tampa',
            'units': 7,
            'cost_cents': 20525,
            'condition': 'lost',
            'bin': 'a1'},
           {'sku': 'ITM-3850',
            'warehouse': 'tampa',
            'units': 4,
            'cost_cents': 10225,
            'condition': 'damaged',
            'bin': 'a1'},
           {'sku': 'ITM-6726',
            'warehouse': 'akron',
            'units': 0,
            'cost_cents': 42050,
            'condition': 'damaged',
            'bin': 'c3'},
           {'sku': 'ITM-7455',
            'warehouse': 'akron',
            'units': 2,
            'cost_cents': 59125,
            'condition': 'held',
            'bin': 'b2'},
           {'sku': 'ITM-9334',
            'warehouse': 'tampa',
            'units': 9,
            'cost_cents': 27225,
            'condition': 'lost',
            'bin': 'b2'},
           {'sku': 'ITM-1267',
            'warehouse': 'reno',
            'units': 5,
            'cost_cents': 6500,
            'condition': 'damaged',
            'bin': 'b2'}]


class PickingTest(unittest.TestCase):
    def test_by_cost_cents_1(self):
        self.assertEqual(
            picking.by_cost_cents(RECORDS[1:10]),
            [{'bin': 'b2',
              'condition': 'held',
              'cost_cents': 59125,
              'sku': 'ITM-7455',
              'units': 2,
              'warehouse': 'akron'},
             {'bin': 'b2',
              'condition': 'held',
              'cost_cents': 51825,
              'sku': 'ITM-3679',
              'units': 0,
              'warehouse': 'dover'},
             {'bin': 'b2',
              'condition': 'lost',
              'cost_cents': 49600,
              'sku': 'ITM-7286',
              'units': 8,
              'warehouse': 'akron'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 49499,
              'sku': 'ITM-6178',
              'units': 0,
              'warehouse': 'boise'},
             {'bin': 'c3',
              'condition': 'damaged',
              'cost_cents': 42050,
              'sku': 'ITM-6726',
              'units': 0,
              'warehouse': 'akron'},
             {'bin': 'b2',
              'condition': 'lost',
              'cost_cents': 27225,
              'sku': 'ITM-9334',
              'units': 9,
              'warehouse': 'tampa'},
             {'bin': 'a1',
              'condition': 'lost',
              'cost_cents': 20525,
              'sku': 'ITM-6502',
              'units': 7,
              'warehouse': 'tampa'},
             {'bin': 'a1',
              'condition': 'damaged',
              'cost_cents': 10225,
              'sku': 'ITM-3850',
              'units': 4,
              'warehouse': 'tampa'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 6500,
              'sku': 'ITM-1267',
              'units': 5,
              'warehouse': 'reno'}],
        )

    def test_skus_by_warehouse_1(self):
        self.assertEqual(
            picking.skus_by_warehouse(RECORDS[2:8]),
            {'akron': ['ITM-6726', 'ITM-7455'],
             'boise': ['ITM-6178'],
             'dover': ['ITM-3679'],
             'tampa': ['ITM-6502', 'ITM-3850']},
        )

    def test_rollup_by_warehouse_1(self):
        self.assertEqual(
            picking.rollup_by_warehouse(RECORDS[3:10]),
            {'akron': {'cost_cents': 101175, 'units': 2},
             'boise': {'cost_cents': 49499, 'units': 0},
             'reno': {'cost_cents': 6500, 'units': 5},
             'tampa': {'cost_cents': 57975, 'units': 20}},
        )

    def test_sku_range_1(self):
        self.assertEqual(
            picking.sku_range(RECORDS[0:9]),
            {'first': 'ITM-0544', 'last': 'ITM-9334'},
        )

    def test_sku_range_2(self):
        self.assertEqual(
            picking.sku_range([]),
            {},
        )

    def test_parse_units_1(self):
        self.assertEqual(
            picking.parse_units(['12', '', '3', '-4', ' 7 ']),
            [12, 3, -4, 7],
        )

    def test_parse_units_2(self):
        self.assertEqual(
            picking.parse_units(['0', 'ten', '-4', '', '2.5']),
            [0, -4],
        )

    def test_count_by_condition_1(self):
        self.assertEqual(
            picking.count_by_condition(RECORDS[0:6]),
            {'damaged': 2, 'held': 1, 'lost': 2, 'ok': 1},
        )

    def test_count_by_condition_2(self):
        self.assertEqual(
            picking.count_by_condition(RECORDS[1:6]),
            {'damaged': 2, 'held': 1, 'lost': 2, 'ok': 0},
        )


if __name__ == "__main__":
    unittest.main()
