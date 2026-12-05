"""Tests for inventory.transfers."""
import unittest

from inventory import transfers

RECORDS = [{'sku': 'ITM-9662',
            'warehouse': 'boise',
            'units': 2,
            'cost_cents': 18150,
            'condition': 'lost',
            'bin': 'a1'},
           {'sku': 'ITM-8060',
            'warehouse': 'akron',
            'units': 0,
            'cost_cents': 39025,
            'condition': 'ok',
            'bin': 'a1'},
           {'sku': 'ITM-7537',
            'warehouse': 'tampa',
            'units': 6,
            'cost_cents': 48450,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-6027',
            'warehouse': 'boise',
            'units': 3,
            'cost_cents': 1225,
            'condition': 'held',
            'bin': 'a1'},
           {'sku': 'ITM-2442',
            'warehouse': 'akron',
            'units': 7,
            'cost_cents': 34950,
            'condition': 'lost',
            'bin': 'c3'},
           {'sku': 'ITM-9477',
            'warehouse': 'boise',
            'units': 9,
            'cost_cents': 26999,
            'condition': 'damaged',
            'bin': 'a1'},
           {'sku': 'ITM-4900',
            'warehouse': 'boise',
            'units': 1,
            'cost_cents': 55625,
            'condition': 'ok',
            'bin': 'b2'},
           {'sku': 'ITM-2139',
            'warehouse': 'akron',
            'units': 8,
            'cost_cents': 55100,
            'condition': 'lost',
            'bin': 'b2'},
           {'sku': 'ITM-3527',
            'warehouse': 'boise',
            'units': 1,
            'cost_cents': 41000,
            'condition': 'held',
            'bin': 'a1'},
           {'sku': 'ITM-8500',
            'warehouse': 'dover',
            'units': 8,
            'cost_cents': 5850,
            'condition': 'ok',
            'bin': 'c3'}]


class TransfersTest(unittest.TestCase):
    def test_review_condition_1(self):
        self.assertEqual(
            transfers.review_condition(RECORDS[2:8]),
            5,
        )

    def test_review_condition_2(self):
        self.assertEqual(
            transfers.review_condition(RECORDS[3:7]),
            3,
        )

    def test_cap_items_1(self):
        self.assertEqual(
            transfers.cap_items(RECORDS[3:8], 28000),
            [{'bin': 'a1',
              'condition': 'held',
              'cost_cents': 1225,
              'sku': 'ITM-6027',
              'units': 3,
              'warehouse': 'boise'},
             {'bin': 'a1',
              'condition': 'damaged',
              'cost_cents': 26999,
              'sku': 'ITM-9477',
              'units': 9,
              'warehouse': 'boise'}],
        )

    def test_cap_items_2(self):
        self.assertEqual(
            transfers.cap_items(RECORDS[0:7], 18000),
            [{'bin': 'a1',
              'condition': 'held',
              'cost_cents': 1225,
              'sku': 'ITM-6027',
              'units': 3,
              'warehouse': 'boise'}],
        )

    def test_find_item_1(self):
        self.assertEqual(
            transfers.find_item(RECORDS[3:10], 'ITM-3527'),
            {'bin': 'a1',
             'condition': 'held',
             'cost_cents': 41000,
             'sku': 'ITM-3527',
             'units': 1,
             'warehouse': 'boise'},
        )

    def test_find_item_2(self):
        self.assertEqual(
            transfers.find_item(RECORDS[2:9], 'ITM-0000'),
            None,
        )

    def test_count_in_condition_1(self):
        self.assertEqual(
            transfers.count_in_condition(RECORDS[1:9], 'held'),
            2,
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            transfers.apply_updates(RECORDS[2:6], [{'sku': 'ITM-2442', 'cost_cents': 35450}, {'sku': 'ITM-0000', 'units': 1}]),
            [{'bin': 'b2',
              'condition': 'damaged',
              'cost_cents': 48450,
              'sku': 'ITM-7537',
              'units': 6,
              'warehouse': 'tampa'},
             {'bin': 'a1',
              'condition': 'held',
              'cost_cents': 1225,
              'sku': 'ITM-6027',
              'units': 3,
              'warehouse': 'boise'},
             {'bin': 'c3',
              'condition': 'lost',
              'cost_cents': 35450,
              'sku': 'ITM-2442',
              'units': 7,
              'warehouse': 'akron'},
             {'bin': 'a1',
              'condition': 'damaged',
              'cost_cents': 26999,
              'sku': 'ITM-9477',
              'units': 9,
              'warehouse': 'boise'}],
        )


if __name__ == "__main__":
    unittest.main()
