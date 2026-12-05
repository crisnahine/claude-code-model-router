"""Tests for inventory.stock."""
import unittest

from inventory import stock

RECORDS = [{'sku': 'ITM-5968',
            'warehouse': 'reno',
            'units': 8,
            'cost_cents': 11550,
            'condition': 'held',
            'bin': 'c3'},
           {'sku': 'ITM-2239',
            'warehouse': 'dover',
            'units': 2,
            'cost_cents': 58950,
            'condition': 'lost',
            'bin': 'b2'},
           {'sku': 'ITM-4328',
            'warehouse': 'tampa',
            'units': 1,
            'cost_cents': 57599,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-5490',
            'warehouse': 'reno',
            'units': 7,
            'cost_cents': 7200,
            'condition': 'ok',
            'bin': 'c3'},
           {'sku': 'ITM-0463',
            'warehouse': 'akron',
            'units': 9,
            'cost_cents': 13050,
            'condition': 'held',
            'bin': 'c3'},
           {'sku': 'ITM-1923',
            'warehouse': 'akron',
            'units': 9,
            'cost_cents': 3899,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-6095',
            'warehouse': 'tampa',
            'units': 7,
            'cost_cents': 25925,
            'condition': 'held',
            'bin': 'a1'},
           {'sku': 'ITM-5535',
            'warehouse': 'boise',
            'units': 3,
            'cost_cents': 56125,
            'condition': 'held',
            'bin': 'a1'},
           {'sku': 'ITM-9598',
            'warehouse': 'reno',
            'units': 7,
            'cost_cents': 52450,
            'condition': 'damaged',
            'bin': 'a1'},
           {'sku': 'ITM-3697',
            'warehouse': 'reno',
            'units': 1,
            'cost_cents': 50825,
            'condition': 'lost',
            'bin': 'b2'}]


class StockTest(unittest.TestCase):
    def test_cap_items_1(self):
        self.assertEqual(
            stock.cap_items(RECORDS[1:8], 13000),
            [{'bin': 'c3',
              'condition': 'ok',
              'cost_cents': 7200,
              'sku': 'ITM-5490',
              'units': 7,
              'warehouse': 'reno'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 3899,
              'sku': 'ITM-1923',
              'units': 9,
              'warehouse': 'akron'}],
        )

    def test_cap_items_2(self):
        self.assertEqual(
            stock.cap_items(RECORDS[2:9], 15000),
            [{'bin': 'c3',
              'condition': 'ok',
              'cost_cents': 7200,
              'sku': 'ITM-5490',
              'units': 7,
              'warehouse': 'reno'},
             {'bin': 'c3',
              'condition': 'held',
              'cost_cents': 13050,
              'sku': 'ITM-0463',
              'units': 9,
              'warehouse': 'akron'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 3899,
              'sku': 'ITM-1923',
              'units': 9,
              'warehouse': 'akron'}],
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            stock.apply_updates(RECORDS[2:10], [{'sku': 'ITM-4328', 'cost_cents': 58099}, {'sku': 'ITM-0000', 'units': 1}]),
            [{'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 58099,
              'sku': 'ITM-4328',
              'units': 1,
              'warehouse': 'tampa'},
             {'bin': 'c3',
              'condition': 'ok',
              'cost_cents': 7200,
              'sku': 'ITM-5490',
              'units': 7,
              'warehouse': 'reno'},
             {'bin': 'c3',
              'condition': 'held',
              'cost_cents': 13050,
              'sku': 'ITM-0463',
              'units': 9,
              'warehouse': 'akron'},
             {'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 3899,
              'sku': 'ITM-1923',
              'units': 9,
              'warehouse': 'akron'},
             {'bin': 'a1',
              'condition': 'held',
              'cost_cents': 25925,
              'sku': 'ITM-6095',
              'units': 7,
              'warehouse': 'tampa'},
             {'bin': 'a1',
              'condition': 'held',
              'cost_cents': 56125,
              'sku': 'ITM-5535',
              'units': 3,
              'warehouse': 'boise'},
             {'bin': 'a1',
              'condition': 'damaged',
              'cost_cents': 52450,
              'sku': 'ITM-9598',
              'units': 7,
              'warehouse': 'reno'},
             {'bin': 'b2',
              'condition': 'lost',
              'cost_cents': 50825,
              'sku': 'ITM-3697',
              'units': 1,
              'warehouse': 'reno'}],
        )

    def test_set_units_1(self):
        self.assertEqual(
            stock.set_units(RECORDS[0], 'ops', 13),
            {'bin': 'c3',
             'condition': 'held',
             'cost_cents': 11550,
             'sku': 'ITM-5968',
             'units': 13,
             'warehouse': 'reno'},
        )

    def test_set_units_2(self):
        self.assertEqual(
            stock.set_units(RECORDS[8], 'lee', 7),
            {'bin': 'a1',
             'condition': 'damaged',
             'cost_cents': 52450,
             'sku': 'ITM-9598',
             'units': 7,
             'warehouse': 'reno'},
        )

    def test_most_units_1(self):
        self.assertEqual(
            stock.most_units(RECORDS[0:5], 1),
            ['ITM-0463'],
        )

    def test_warehouse_summary_1(self):
        self.assertEqual(
            stock.warehouse_summary(RECORDS[3:7], 'akron'),
            {'average': 8474.5, 'count': 2},
        )

    def test_warehouse_summary_2(self):
        self.assertEqual(
            stock.warehouse_summary(RECORDS[2:10], 'nobody'),
            {'average': 0, 'count': 0},
        )

    def test_count_by_condition_1(self):
        self.assertEqual(
            stock.count_by_condition(RECORDS[1:5]),
            {'damaged': 1, 'held': 1, 'lost': 1, 'ok': 1},
        )

    def test_count_by_condition_2(self):
        self.assertEqual(
            stock.count_by_condition(RECORDS[1:8]),
            {'damaged': 2, 'held': 3, 'lost': 1, 'ok': 1},
        )


if __name__ == "__main__":
    unittest.main()
