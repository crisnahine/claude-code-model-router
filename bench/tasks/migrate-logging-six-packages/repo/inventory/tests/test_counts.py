"""Tests for inventory.counts."""
import unittest

from inventory import counts

RECORDS = [{'sku': 'ITM-9147',
            'warehouse': 'boise',
            'units': 4,
            'cost_cents': 47050,
            'condition': 'damaged',
            'bin': 'a1'},
           {'sku': 'ITM-4438',
            'warehouse': 'tampa',
            'units': 8,
            'cost_cents': 15725,
            'condition': 'ok',
            'bin': 'b2'},
           {'sku': 'ITM-8476',
            'warehouse': 'tampa',
            'units': 7,
            'cost_cents': 17699,
            'condition': 'lost',
            'bin': 'c3'},
           {'sku': 'ITM-6706',
            'warehouse': 'akron',
            'units': 9,
            'cost_cents': 8799,
            'condition': 'held',
            'bin': 'a1'},
           {'sku': 'ITM-9016',
            'warehouse': 'akron',
            'units': 3,
            'cost_cents': 12999,
            'condition': 'ok',
            'bin': 'c3'},
           {'sku': 'ITM-0494',
            'warehouse': 'reno',
            'units': 1,
            'cost_cents': 30350,
            'condition': 'ok',
            'bin': 'c3'},
           {'sku': 'ITM-0092',
            'warehouse': 'boise',
            'units': 0,
            'cost_cents': 3250,
            'condition': 'damaged',
            'bin': 'c3'},
           {'sku': 'ITM-4367',
            'warehouse': 'akron',
            'units': 1,
            'cost_cents': 14850,
            'condition': 'lost',
            'bin': 'c3'},
           {'sku': 'ITM-7479',
            'warehouse': 'akron',
            'units': 4,
            'cost_cents': 37325,
            'condition': 'ok',
            'bin': 'c3'},
           {'sku': 'ITM-5590',
            'warehouse': 'dover',
            'units': 1,
            'cost_cents': 18125,
            'condition': 'held',
            'bin': 'c3'}]


class CountsTest(unittest.TestCase):
    def test_warehouse_summary_1(self):
        self.assertEqual(
            counts.warehouse_summary(RECORDS[0:9], 'boise'),
            {'average': 25150.0, 'count': 2},
        )

    def test_warehouse_summary_2(self):
        self.assertEqual(
            counts.warehouse_summary(RECORDS[2:9], 'nobody'),
            {'average': 0, 'count': 0},
        )

    def test_total_by_bin_1(self):
        self.assertEqual(
            counts.total_by_bin(RECORDS[2:8]),
            {'a1': 8799, 'c3': 79148},
        )

    def test_total_by_bin_2(self):
        self.assertEqual(
            counts.total_by_bin(RECORDS[1:8]),
            {'a1': 8799, 'b2': 15725, 'c3': 79148},
        )

    def test_move_held_to_damaged_1(self):
        self.assertEqual(
            counts.move_held_to_damaged(RECORDS[0:7], True),
            [],
        )

    def test_move_held_to_damaged_2(self):
        self.assertEqual(
            counts.move_held_to_damaged(RECORDS[2:6], False),
            [{'bin': 'a1',
              'condition': 'damaged',
              'cost_cents': 8799,
              'sku': 'ITM-6706',
              'units': 9,
              'warehouse': 'akron'}],
        )

    def test_by_cost_cents_1(self):
        self.assertEqual(
            counts.by_cost_cents(RECORDS[1:5]),
            [{'bin': 'c3',
              'condition': 'lost',
              'cost_cents': 17699,
              'sku': 'ITM-8476',
              'units': 7,
              'warehouse': 'tampa'},
             {'bin': 'b2',
              'condition': 'ok',
              'cost_cents': 15725,
              'sku': 'ITM-4438',
              'units': 8,
              'warehouse': 'tampa'},
             {'bin': 'c3',
              'condition': 'ok',
              'cost_cents': 12999,
              'sku': 'ITM-9016',
              'units': 3,
              'warehouse': 'akron'},
             {'bin': 'a1',
              'condition': 'held',
              'cost_cents': 8799,
              'sku': 'ITM-6706',
              'units': 9,
              'warehouse': 'akron'}],
        )

    def test_count_in_condition_1(self):
        self.assertEqual(
            counts.count_in_condition(RECORDS[1:7], 'damaged'),
            1,
        )


if __name__ == "__main__":
    unittest.main()
