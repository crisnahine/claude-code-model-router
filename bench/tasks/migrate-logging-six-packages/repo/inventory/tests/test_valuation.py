"""Tests for inventory.valuation."""
import unittest

from inventory import valuation

RECORDS = [{'sku': 'ITM-3733',
            'warehouse': 'dover',
            'units': 3,
            'cost_cents': 48550,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-1949',
            'warehouse': 'dover',
            'units': 5,
            'cost_cents': 33900,
            'condition': 'lost',
            'bin': 'c3'},
           {'sku': 'ITM-1874',
            'warehouse': 'akron',
            'units': 8,
            'cost_cents': 13599,
            'condition': 'held',
            'bin': 'b2'},
           {'sku': 'ITM-0266',
            'warehouse': 'reno',
            'units': 0,
            'cost_cents': 22299,
            'condition': 'ok',
            'bin': 'c3'},
           {'sku': 'ITM-3534',
            'warehouse': 'tampa',
            'units': 2,
            'cost_cents': 21725,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-7004',
            'warehouse': 'reno',
            'units': 5,
            'cost_cents': 2625,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-6440',
            'warehouse': 'boise',
            'units': 3,
            'cost_cents': 28150,
            'condition': 'lost',
            'bin': 'a1'},
           {'sku': 'ITM-8884',
            'warehouse': 'tampa',
            'units': 2,
            'cost_cents': 47250,
            'condition': 'damaged',
            'bin': 'b2'},
           {'sku': 'ITM-6881',
            'warehouse': 'dover',
            'units': 0,
            'cost_cents': 23300,
            'condition': 'lost',
            'bin': 'a1'},
           {'sku': 'ITM-8698',
            'warehouse': 'dover',
            'units': 2,
            'cost_cents': 4225,
            'condition': 'held',
            'bin': 'c3'}]


class ValuationTest(unittest.TestCase):
    def test_count_in_condition_1(self):
        self.assertEqual(
            valuation.count_in_condition(RECORDS[2:7], 'damaged'),
            2,
        )

    def test_scale_cost_cents_1(self):
        self.assertEqual(
            valuation.scale_cost_cents(RECORDS[0:5], 90),
            [43695, 30510, 12239, 20069, 19553],
        )

    def test_scale_cost_cents_2(self):
        self.assertEqual(
            valuation.scale_cost_cents(RECORDS[0:6], 110),
            [53405, 37290, 14959, 24529, 23898, 2888],
        )

    def test_over_units_1(self):
        self.assertEqual(
            valuation.over_units(RECORDS[0:4], 6),
            ['ITM-1874'],
        )

    def test_over_units_2(self):
        self.assertEqual(
            valuation.over_units(RECORDS[1:8], 9),
            [],
        )

    def test_item_problems_1(self):
        self.assertEqual(
            valuation.item_problems({'sku': 'ITM-0266', 'warehouse': 'reno', 'units': -1, 'cost_cents': 22299, 'condition': 'unknown', 'bin': 'c3'}),
            ['negative units', 'unknown condition'],
        )

    def test_set_units_1(self):
        self.assertEqual(
            valuation.set_units(RECORDS[0], 'ops', 4),
            {'bin': 'b2',
             'condition': 'damaged',
             'cost_cents': 48550,
             'sku': 'ITM-3733',
             'units': 4,
             'warehouse': 'dover'},
        )

    def test_set_units_2(self):
        self.assertEqual(
            valuation.set_units(RECORDS[3], 'ops', 0),
            {'bin': 'c3',
             'condition': 'ok',
             'cost_cents': 22299,
             'sku': 'ITM-0266',
             'units': 0,
             'warehouse': 'reno'},
        )


if __name__ == "__main__":
    unittest.main()
