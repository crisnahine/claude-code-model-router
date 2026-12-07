"""Tests for catalog.categories."""
import unittest

from catalog import categories

RECORDS = [{'sku': 'SKU-1521',
            'brand': 'keystone',
            'variants': 7,
            'price_cents': 46500,
            'stage': 'live',
            'category': 'kitchen'},
           {'sku': 'SKU-1288',
            'brand': 'zenith',
            'variants': 0,
            'price_cents': 33000,
            'stage': 'paused',
            'category': 'tools'},
           {'sku': 'SKU-3942',
            'brand': 'keystone',
            'variants': 0,
            'price_cents': 50025,
            'stage': 'draft',
            'category': 'tools'},
           {'sku': 'SKU-6897',
            'brand': 'lumen',
            'variants': 1,
            'price_cents': 59199,
            'stage': 'retired',
            'category': 'kitchen'},
           {'sku': 'SKU-7362',
            'brand': 'keystone',
            'variants': 7,
            'price_cents': 35300,
            'stage': 'live',
            'category': 'tools'},
           {'sku': 'SKU-9695',
            'brand': 'lumen',
            'variants': 0,
            'price_cents': 650,
            'stage': 'paused',
            'category': 'tools'},
           {'sku': 'SKU-2547',
            'brand': 'north',
            'variants': 0,
            'price_cents': 48325,
            'stage': 'draft',
            'category': 'kitchen'},
           {'sku': 'SKU-1424',
            'brand': 'keystone',
            'variants': 5,
            'price_cents': 48200,
            'stage': 'retired',
            'category': 'garden'},
           {'sku': 'SKU-0933',
            'brand': 'lumen',
            'variants': 8,
            'price_cents': 56450,
            'stage': 'paused',
            'category': 'tools'},
           {'sku': 'SKU-2556',
            'brand': 'north',
            'variants': 2,
            'price_cents': 48100,
            'stage': 'retired',
            'category': 'tools'}]


class CategoriesTest(unittest.TestCase):
    def test_over_variants_1(self):
        self.assertEqual(
            categories.over_variants(RECORDS[1:5], 5),
            ['SKU-7362'],
        )

    def test_over_variants_2(self):
        self.assertEqual(
            categories.over_variants(RECORDS[3:10], 9),
            [],
        )

    def test_most_variants_1(self):
        self.assertEqual(
            categories.most_variants(RECORDS[1:5], 2),
            ['SKU-7362', 'SKU-6897'],
        )

    def test_total_by_category_1(self):
        self.assertEqual(
            categories.total_by_category(RECORDS[3:9]),
            {'garden': 48200, 'kitchen': 107524, 'tools': 92400},
        )

    def test_total_by_category_2(self):
        self.assertEqual(
            categories.total_by_category(RECORDS[0:5]),
            {'kitchen': 105699, 'tools': 118325},
        )

    def test_apply_updates_1(self):
        self.assertEqual(
            categories.apply_updates(RECORDS[3:7], [{'sku': 'SKU-2547', 'price_cents': 48825}, {'sku': 'SKU-0000', 'variants': 1}]),
            [{'brand': 'lumen',
              'category': 'kitchen',
              'price_cents': 59199,
              'sku': 'SKU-6897',
              'stage': 'retired',
              'variants': 1},
             {'brand': 'keystone',
              'category': 'tools',
              'price_cents': 35300,
              'sku': 'SKU-7362',
              'stage': 'live',
              'variants': 7},
             {'brand': 'lumen',
              'category': 'tools',
              'price_cents': 650,
              'sku': 'SKU-9695',
              'stage': 'paused',
              'variants': 0},
             {'brand': 'north',
              'category': 'kitchen',
              'price_cents': 48825,
              'sku': 'SKU-2547',
              'stage': 'draft',
              'variants': 0}],
        )

    def test_parse_variants_1(self):
        self.assertEqual(
            categories.parse_variants(['-4', '2.5', ' 7 ', '0', '3']),
            [-4, 7, 0, 3],
        )

    def test_parse_variants_2(self):
        self.assertEqual(
            categories.parse_variants(['08', '3', 'x1', '', ' 7 ']),
            [8, 3, 7],
        )


if __name__ == "__main__":
    unittest.main()
