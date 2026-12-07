"""Tests for catalog.products."""
import unittest

from catalog import products

RECORDS = [{'sku': 'SKU-8102',
            'brand': 'north',
            'variants': 9,
            'price_cents': 19000,
            'stage': 'live',
            'category': 'garden'},
           {'sku': 'SKU-9153',
            'brand': 'zenith',
            'variants': 1,
            'price_cents': 46800,
            'stage': 'retired',
            'category': 'garden'},
           {'sku': 'SKU-5106',
            'brand': 'lumen',
            'variants': 5,
            'price_cents': 3325,
            'stage': 'paused',
            'category': 'tools'},
           {'sku': 'SKU-1086',
            'brand': 'orbit',
            'variants': 5,
            'price_cents': 54300,
            'stage': 'draft',
            'category': 'kitchen'},
           {'sku': 'SKU-6793',
            'brand': 'lumen',
            'variants': 2,
            'price_cents': 19600,
            'stage': 'retired',
            'category': 'garden'},
           {'sku': 'SKU-2183',
            'brand': 'orbit',
            'variants': 8,
            'price_cents': 27400,
            'stage': 'draft',
            'category': 'garden'},
           {'sku': 'SKU-0743',
            'brand': 'lumen',
            'variants': 5,
            'price_cents': 50100,
            'stage': 'retired',
            'category': 'tools'},
           {'sku': 'SKU-2565',
            'brand': 'zenith',
            'variants': 8,
            'price_cents': 20100,
            'stage': 'retired',
            'category': 'kitchen'},
           {'sku': 'SKU-9915',
            'brand': 'north',
            'variants': 7,
            'price_cents': 37400,
            'stage': 'retired',
            'category': 'garden'},
           {'sku': 'SKU-3978',
            'brand': 'orbit',
            'variants': 8,
            'price_cents': 56025,
            'stage': 'draft',
            'category': 'tools'}]


class ProductsTest(unittest.TestCase):
    def test_category_shares_1(self):
        self.assertEqual(
            products.category_shares(RECORDS[2:7]),
            {'garden': 30, 'kitchen': 35, 'tools': 34},
        )

    def test_plan_retries_1(self):
        self.assertEqual(
            products.plan_retries(RECORDS[2:7], 3),
            [['SKU-5106', 3], ['SKU-1086', 3], ['SKU-6793', 3], ['SKU-2183', 3], ['SKU-0743', 3]],
        )

    def test_plan_retries_2(self):
        self.assertEqual(
            products.plan_retries(RECORDS[3:10], 4),
            [['SKU-1086', 2],
             ['SKU-6793', 3],
             ['SKU-2183', 1],
             ['SKU-0743', 2],
             ['SKU-2565', 1],
             ['SKU-9915', 4],
             ['SKU-3978', 1]],
        )

    def test_review_stage_1(self):
        self.assertEqual(
            products.review_stage(RECORDS[2:9]),
            7,
        )

    def test_review_stage_2(self):
        self.assertEqual(
            products.review_stage(RECORDS[2:10]),
            8,
        )

    def test_by_price_cents_1(self):
        self.assertEqual(
            products.by_price_cents(RECORDS[3:7]),
            [{'brand': 'orbit',
              'category': 'kitchen',
              'price_cents': 54300,
              'sku': 'SKU-1086',
              'stage': 'draft',
              'variants': 5},
             {'brand': 'lumen',
              'category': 'tools',
              'price_cents': 50100,
              'sku': 'SKU-0743',
              'stage': 'retired',
              'variants': 5},
             {'brand': 'orbit',
              'category': 'garden',
              'price_cents': 27400,
              'sku': 'SKU-2183',
              'stage': 'draft',
              'variants': 8},
             {'brand': 'lumen',
              'category': 'garden',
              'price_cents': 19600,
              'sku': 'SKU-6793',
              'stage': 'retired',
              'variants': 2}],
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            products.apply_updates(RECORDS[3:9], [{'sku': 'SKU-1086', 'price_cents': 54800}, {'sku': 'SKU-0000', 'variants': 1}]),
            [{'brand': 'orbit',
              'category': 'kitchen',
              'price_cents': 54800,
              'sku': 'SKU-1086',
              'stage': 'draft',
              'variants': 5},
             {'brand': 'lumen',
              'category': 'garden',
              'price_cents': 19600,
              'sku': 'SKU-6793',
              'stage': 'retired',
              'variants': 2},
             {'brand': 'orbit',
              'category': 'garden',
              'price_cents': 27400,
              'sku': 'SKU-2183',
              'stage': 'draft',
              'variants': 8},
             {'brand': 'lumen',
              'category': 'tools',
              'price_cents': 50100,
              'sku': 'SKU-0743',
              'stage': 'retired',
              'variants': 5},
             {'brand': 'zenith',
              'category': 'kitchen',
              'price_cents': 20100,
              'sku': 'SKU-2565',
              'stage': 'retired',
              'variants': 8},
             {'brand': 'north',
              'category': 'garden',
              'price_cents': 37400,
              'sku': 'SKU-9915',
              'stage': 'retired',
              'variants': 7}],
        )

    def test_find_product_1(self):
        self.assertEqual(
            products.find_product(RECORDS[3:9], 'SKU-2183'),
            {'brand': 'orbit',
             'category': 'garden',
             'price_cents': 27400,
             'sku': 'SKU-2183',
             'stage': 'draft',
             'variants': 8},
        )

    def test_find_product_2(self):
        self.assertEqual(
            products.find_product(RECORDS[2:10], 'SKU-0000'),
            None,
        )

    def test_count_by_stage_1(self):
        self.assertEqual(
            products.count_by_stage(RECORDS[0:10]),
            {'draft': 3, 'live': 1, 'paused': 1, 'retired': 5},
        )

    def test_count_by_stage_2(self):
        self.assertEqual(
            products.count_by_stage(RECORDS[0:5]),
            {'draft': 1, 'live': 1, 'paused': 1, 'retired': 2},
        )


if __name__ == "__main__":
    unittest.main()
