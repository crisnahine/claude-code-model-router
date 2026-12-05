"""Tests for inventory.holds."""
import unittest

from inventory import holds

RECORDS = [{'sku': 'ITM-4575',
            'warehouse': 'akron',
            'units': 2,
            'cost_cents': 23400,
            'condition': 'ok',
            'bin': 'b2'},
           {'sku': 'ITM-2668',
            'warehouse': 'tampa',
            'units': 4,
            'cost_cents': 53350,
            'condition': 'lost',
            'bin': 'a1'},
           {'sku': 'ITM-5238',
            'warehouse': 'boise',
            'units': 9,
            'cost_cents': 9600,
            'condition': 'held',
            'bin': 'c3'},
           {'sku': 'ITM-6804',
            'warehouse': 'akron',
            'units': 0,
            'cost_cents': 9900,
            'condition': 'damaged',
            'bin': 'c3'},
           {'sku': 'ITM-0579',
            'warehouse': 'reno',
            'units': 9,
            'cost_cents': 51650,
            'condition': 'lost',
            'bin': 'b2'},
           {'sku': 'ITM-4001',
            'warehouse': 'reno',
            'units': 0,
            'cost_cents': 18799,
            'condition': 'damaged',
            'bin': 'c3'},
           {'sku': 'ITM-0023',
            'warehouse': 'boise',
            'units': 3,
            'cost_cents': 57325,
            'condition': 'lost',
            'bin': 'c3'},
           {'sku': 'ITM-5545',
            'warehouse': 'akron',
            'units': 4,
            'cost_cents': 45225,
            'condition': 'damaged',
            'bin': 'c3'},
           {'sku': 'ITM-7612',
            'warehouse': 'tampa',
            'units': 4,
            'cost_cents': 39100,
            'condition': 'lost',
            'bin': 'b2'},
           {'sku': 'ITM-9019',
            'warehouse': 'dover',
            'units': 3,
            'cost_cents': 53599,
            'condition': 'lost',
            'bin': 'c3'}]


class HoldsTest(unittest.TestCase):
    def test_drop_damaged_1(self):
        self.assertEqual(
            holds.drop_damaged(RECORDS[0:6]),
            [{'bin': 'b2',
              'condition': 'ok',
              'cost_cents': 23400,
              'sku': 'ITM-4575',
              'units': 2,
              'warehouse': 'akron'},
             {'bin': 'a1',
              'condition': 'lost',
              'cost_cents': 53350,
              'sku': 'ITM-2668',
              'units': 4,
              'warehouse': 'tampa'},
             {'bin': 'c3',
              'condition': 'held',
              'cost_cents': 9600,
              'sku': 'ITM-5238',
              'units': 9,
              'warehouse': 'boise'},
             {'bin': 'b2',
              'condition': 'lost',
              'cost_cents': 51650,
              'sku': 'ITM-0579',
              'units': 9,
              'warehouse': 'reno'}],
        )

    def test_drop_damaged_2(self):
        self.assertEqual(
            holds.drop_damaged(RECORDS[1:7]),
            [{'bin': 'a1',
              'condition': 'lost',
              'cost_cents': 53350,
              'sku': 'ITM-2668',
              'units': 4,
              'warehouse': 'tampa'},
             {'bin': 'c3',
              'condition': 'held',
              'cost_cents': 9600,
              'sku': 'ITM-5238',
              'units': 9,
              'warehouse': 'boise'},
             {'bin': 'b2',
              'condition': 'lost',
              'cost_cents': 51650,
              'sku': 'ITM-0579',
              'units': 9,
              'warehouse': 'reno'},
             {'bin': 'c3',
              'condition': 'lost',
              'cost_cents': 57325,
              'sku': 'ITM-0023',
              'units': 3,
              'warehouse': 'boise'}],
        )

    def test_most_units_1(self):
        self.assertEqual(
            holds.most_units(RECORDS[2:6], 1),
            ['ITM-0579'],
        )

    def test_flag_damaged_1(self):
        self.assertEqual(
            holds.flag_damaged(RECORDS[1:5], 'sam', 'duplicate'),
            1,
        )

    def test_flag_damaged_2(self):
        self.assertEqual(
            holds.flag_damaged(RECORDS[2:7], 'ops', 'fraud check'),
            2,
        )

    def test_cap_items_1(self):
        self.assertEqual(
            holds.cap_items(RECORDS[2:9], 37000),
            [{'bin': 'c3',
              'condition': 'held',
              'cost_cents': 9600,
              'sku': 'ITM-5238',
              'units': 9,
              'warehouse': 'boise'},
             {'bin': 'c3',
              'condition': 'damaged',
              'cost_cents': 9900,
              'sku': 'ITM-6804',
              'units': 0,
              'warehouse': 'akron'},
             {'bin': 'c3',
              'condition': 'damaged',
              'cost_cents': 18799,
              'sku': 'ITM-4001',
              'units': 0,
              'warehouse': 'reno'}],
        )

    def test_cap_items_2(self):
        self.assertEqual(
            holds.cap_items(RECORDS[2:8], 22000),
            [{'bin': 'c3',
              'condition': 'held',
              'cost_cents': 9600,
              'sku': 'ITM-5238',
              'units': 9,
              'warehouse': 'boise'},
             {'bin': 'c3',
              'condition': 'damaged',
              'cost_cents': 9900,
              'sku': 'ITM-6804',
              'units': 0,
              'warehouse': 'akron'},
             {'bin': 'c3',
              'condition': 'damaged',
              'cost_cents': 18799,
              'sku': 'ITM-4001',
              'units': 0,
              'warehouse': 'reno'}],
        )

    def test_rollup_by_warehouse_1(self):
        self.assertEqual(
            holds.rollup_by_warehouse(RECORDS[2:7]),
            {'akron': {'cost_cents': 9900, 'units': 0},
             'boise': {'cost_cents': 66925, 'units': 12},
             'reno': {'cost_cents': 70449, 'units': 9}},
        )


if __name__ == "__main__":
    unittest.main()
