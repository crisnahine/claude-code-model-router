"""Tests for catalog.pricing."""
import unittest

from catalog import pricing

RECORDS = [{'sku': 'SKU-0741',
            'brand': 'orbit',
            'variants': 0,
            'price_cents': 48099,
            'stage': 'paused',
            'category': 'kitchen'},
           {'sku': 'SKU-3483',
            'brand': 'north',
            'variants': 6,
            'price_cents': 14150,
            'stage': 'draft',
            'category': 'garden'},
           {'sku': 'SKU-7466',
            'brand': 'north',
            'variants': 4,
            'price_cents': 15399,
            'stage': 'retired',
            'category': 'garden'},
           {'sku': 'SKU-7333',
            'brand': 'keystone',
            'variants': 2,
            'price_cents': 60050,
            'stage': 'live',
            'category': 'tools'},
           {'sku': 'SKU-7352',
            'brand': 'zenith',
            'variants': 8,
            'price_cents': 250,
            'stage': 'retired',
            'category': 'kitchen'},
           {'sku': 'SKU-9620',
            'brand': 'keystone',
            'variants': 8,
            'price_cents': 35050,
            'stage': 'paused',
            'category': 'kitchen'},
           {'sku': 'SKU-9122',
            'brand': 'keystone',
            'variants': 8,
            'price_cents': 33550,
            'stage': 'draft',
            'category': 'garden'},
           {'sku': 'SKU-6013',
            'brand': 'keystone',
            'variants': 4,
            'price_cents': 39225,
            'stage': 'retired',
            'category': 'tools'},
           {'sku': 'SKU-9179',
            'brand': 'keystone',
            'variants': 3,
            'price_cents': 42500,
            'stage': 'live',
            'category': 'kitchen'},
           {'sku': 'SKU-3447',
            'brand': 'orbit',
            'variants': 9,
            'price_cents': 14899,
            'stage': 'retired',
            'category': 'garden'}]


class PricingTest(unittest.TestCase):
    def test_page_of_products_1(self):
        self.assertEqual(
            pricing.page_of_products(RECORDS[3:7], 1, 2),
            {'items': ['SKU-7333', 'SKU-7352'], 'more': True},
        )

    def test_flag_paused_1(self):
        self.assertEqual(
            pricing.flag_paused(RECORDS[3:9], 'ops', 'expired'),
            1,
        )

    def test_flag_paused_2(self):
        self.assertEqual(
            pricing.flag_paused(RECORDS[3:7], 'ops', 'customer request'),
            1,
        )

    def test_sku_range_1(self):
        self.assertEqual(
            pricing.sku_range(RECORDS[1:6]),
            {'first': 'SKU-3483', 'last': 'SKU-9620'},
        )

    def test_sku_range_2(self):
        self.assertEqual(
            pricing.sku_range([]),
            {},
        )

    def test_rollup_by_brand_1(self):
        self.assertEqual(
            pricing.rollup_by_brand(RECORDS[0:10]),
            {'keystone': {'price_cents': 210375, 'variants': 25},
             'north': {'price_cents': 29549, 'variants': 10},
             'orbit': {'price_cents': 62998, 'variants': 9},
             'zenith': {'price_cents': 250, 'variants': 8}},
        )

    def test_plan_retries_1(self):
        self.assertEqual(
            pricing.plan_retries(RECORDS[1:10], 4),
            [['SKU-3483', 3],
             ['SKU-7466', 1],
             ['SKU-7333', 3],
             ['SKU-7352', 1],
             ['SKU-9620', 1],
             ['SKU-9122', 1],
             ['SKU-6013', 1],
             ['SKU-9179', 4],
             ['SKU-3447', 2]],
        )

    def test_plan_retries_2(self):
        self.assertEqual(
            pricing.plan_retries(RECORDS[1:7], 3),
            [['SKU-3483', 1],
             ['SKU-7466', 2],
             ['SKU-7333', 3],
             ['SKU-7352', 3],
             ['SKU-9620', 3],
             ['SKU-9122', 3]],
        )

    def test_drop_paused_1(self):
        self.assertEqual(
            pricing.drop_paused(RECORDS[2:6]),
            [{'brand': 'north',
              'category': 'garden',
              'price_cents': 15399,
              'sku': 'SKU-7466',
              'stage': 'retired',
              'variants': 4},
             {'brand': 'keystone',
              'category': 'tools',
              'price_cents': 60050,
              'sku': 'SKU-7333',
              'stage': 'live',
              'variants': 2},
             {'brand': 'zenith',
              'category': 'kitchen',
              'price_cents': 250,
              'sku': 'SKU-7352',
              'stage': 'retired',
              'variants': 8}],
        )

    def test_drop_paused_2(self):
        self.assertEqual(
            pricing.drop_paused(RECORDS[1:7]),
            [{'brand': 'north',
              'category': 'garden',
              'price_cents': 14150,
              'sku': 'SKU-3483',
              'stage': 'draft',
              'variants': 6},
             {'brand': 'north',
              'category': 'garden',
              'price_cents': 15399,
              'sku': 'SKU-7466',
              'stage': 'retired',
              'variants': 4},
             {'brand': 'keystone',
              'category': 'tools',
              'price_cents': 60050,
              'sku': 'SKU-7333',
              'stage': 'live',
              'variants': 2},
             {'brand': 'zenith',
              'category': 'kitchen',
              'price_cents': 250,
              'sku': 'SKU-7352',
              'stage': 'retired',
              'variants': 8},
             {'brand': 'keystone',
              'category': 'garden',
              'price_cents': 33550,
              'sku': 'SKU-9122',
              'stage': 'draft',
              'variants': 8}],
        )


if __name__ == "__main__":
    unittest.main()
