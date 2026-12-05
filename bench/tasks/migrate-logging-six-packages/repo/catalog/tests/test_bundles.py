"""Tests for catalog.bundles."""
import unittest

from catalog import bundles

RECORDS = [{'sku': 'SKU-7445',
            'brand': 'lumen',
            'variants': 5,
            'price_cents': 14050,
            'stage': 'live',
            'category': 'garden'},
           {'sku': 'SKU-0849',
            'brand': 'orbit',
            'variants': 1,
            'price_cents': 15125,
            'stage': 'draft',
            'category': 'tools'},
           {'sku': 'SKU-0303',
            'brand': 'keystone',
            'variants': 2,
            'price_cents': 2750,
            'stage': 'retired',
            'category': 'tools'},
           {'sku': 'SKU-5505',
            'brand': 'zenith',
            'variants': 9,
            'price_cents': 20699,
            'stage': 'paused',
            'category': 'tools'},
           {'sku': 'SKU-8254',
            'brand': 'orbit',
            'variants': 9,
            'price_cents': 7199,
            'stage': 'paused',
            'category': 'tools'},
           {'sku': 'SKU-4376',
            'brand': 'north',
            'variants': 0,
            'price_cents': 16699,
            'stage': 'draft',
            'category': 'kitchen'},
           {'sku': 'SKU-5819',
            'brand': 'lumen',
            'variants': 2,
            'price_cents': 15800,
            'stage': 'live',
            'category': 'kitchen'},
           {'sku': 'SKU-2321',
            'brand': 'lumen',
            'variants': 7,
            'price_cents': 45499,
            'stage': 'draft',
            'category': 'garden'},
           {'sku': 'SKU-1433',
            'brand': 'keystone',
            'variants': 2,
            'price_cents': 25325,
            'stage': 'retired',
            'category': 'garden'},
           {'sku': 'SKU-4585',
            'brand': 'zenith',
            'variants': 0,
            'price_cents': 19100,
            'stage': 'live',
            'category': 'tools'}]


class BundlesTest(unittest.TestCase):
    def test_total_by_category_1(self):
        self.assertEqual(
            bundles.total_by_category(RECORDS[3:10]),
            {'garden': 70824, 'kitchen': 32499, 'tools': 46998},
        )

    def test_total_by_category_2(self):
        self.assertEqual(
            bundles.total_by_category(RECORDS[2:10]),
            {'garden': 70824, 'kitchen': 32499, 'tools': 49748},
        )

    def test_by_price_cents_1(self):
        self.assertEqual(
            bundles.by_price_cents(RECORDS[2:6]),
            [{'brand': 'zenith',
              'category': 'tools',
              'price_cents': 20699,
              'sku': 'SKU-5505',
              'stage': 'paused',
              'variants': 9},
             {'brand': 'north',
              'category': 'kitchen',
              'price_cents': 16699,
              'sku': 'SKU-4376',
              'stage': 'draft',
              'variants': 0},
             {'brand': 'orbit',
              'category': 'tools',
              'price_cents': 7199,
              'sku': 'SKU-8254',
              'stage': 'paused',
              'variants': 9},
             {'brand': 'keystone',
              'category': 'tools',
              'price_cents': 2750,
              'sku': 'SKU-0303',
              'stage': 'retired',
              'variants': 2}],
        )

    def test_product_problems_1(self):
        self.assertEqual(
            bundles.product_problems({'sku': 'SKU-8254', 'brand': 'orbit', 'variants': -1, 'price_cents': 7199, 'stage': 'unknown', 'category': 'tools'}),
            ['negative variants', 'unknown stage'],
        )

    def test_review_stage_1(self):
        self.assertEqual(
            bundles.review_stage(RECORDS[1:6]),
            5,
        )

    def test_review_stage_2(self):
        self.assertEqual(
            bundles.review_stage(RECORDS[2:6]),
            4,
        )

    def test_count_in_stage_1(self):
        self.assertEqual(
            bundles.count_in_stage(RECORDS[1:8], 'live'),
            1,
        )

    def test_cap_products_1(self):
        self.assertEqual(
            bundles.cap_products(RECORDS[0:8], 3),
            [{'brand': 'orbit',
              'category': 'tools',
              'price_cents': 15125,
              'sku': 'SKU-0849',
              'stage': 'draft',
              'variants': 1},
             {'brand': 'keystone',
              'category': 'tools',
              'price_cents': 2750,
              'sku': 'SKU-0303',
              'stage': 'retired',
              'variants': 2},
             {'brand': 'north',
              'category': 'kitchen',
              'price_cents': 16699,
              'sku': 'SKU-4376',
              'stage': 'draft',
              'variants': 0},
             {'brand': 'lumen',
              'category': 'kitchen',
              'price_cents': 15800,
              'sku': 'SKU-5819',
              'stage': 'live',
              'variants': 2}],
        )

    def test_cap_products_2(self):
        self.assertEqual(
            bundles.cap_products(RECORDS[0:6], 4),
            [{'brand': 'orbit',
              'category': 'tools',
              'price_cents': 15125,
              'sku': 'SKU-0849',
              'stage': 'draft',
              'variants': 1},
             {'brand': 'keystone',
              'category': 'tools',
              'price_cents': 2750,
              'sku': 'SKU-0303',
              'stage': 'retired',
              'variants': 2},
             {'brand': 'north',
              'category': 'kitchen',
              'price_cents': 16699,
              'sku': 'SKU-4376',
              'stage': 'draft',
              'variants': 0}],
        )


if __name__ == "__main__":
    unittest.main()
