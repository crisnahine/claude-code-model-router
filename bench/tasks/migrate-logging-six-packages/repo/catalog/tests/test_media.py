"""Tests for catalog.media."""
import unittest

from catalog import media

RECORDS = [{'sku': 'SKU-8244',
            'brand': 'orbit',
            'variants': 1,
            'price_cents': 3325,
            'stage': 'live',
            'category': 'tools'},
           {'sku': 'SKU-4617',
            'brand': 'north',
            'variants': 3,
            'price_cents': 9200,
            'stage': 'paused',
            'category': 'tools'},
           {'sku': 'SKU-4906',
            'brand': 'keystone',
            'variants': 1,
            'price_cents': 27099,
            'stage': 'retired',
            'category': 'tools'},
           {'sku': 'SKU-6325',
            'brand': 'orbit',
            'variants': 4,
            'price_cents': 15100,
            'stage': 'draft',
            'category': 'garden'},
           {'sku': 'SKU-6771',
            'brand': 'orbit',
            'variants': 5,
            'price_cents': 36399,
            'stage': 'draft',
            'category': 'tools'},
           {'sku': 'SKU-3193',
            'brand': 'lumen',
            'variants': 4,
            'price_cents': 58050,
            'stage': 'draft',
            'category': 'garden'},
           {'sku': 'SKU-1431',
            'brand': 'keystone',
            'variants': 1,
            'price_cents': 32850,
            'stage': 'retired',
            'category': 'kitchen'},
           {'sku': 'SKU-5128',
            'brand': 'lumen',
            'variants': 1,
            'price_cents': 4525,
            'stage': 'retired',
            'category': 'garden'},
           {'sku': 'SKU-5623',
            'brand': 'keystone',
            'variants': 0,
            'price_cents': 42350,
            'stage': 'draft',
            'category': 'garden'},
           {'sku': 'SKU-6847',
            'brand': 'orbit',
            'variants': 0,
            'price_cents': 58500,
            'stage': 'draft',
            'category': 'garden'}]


class MediaTest(unittest.TestCase):
    def test_apply_updates_1(self):
        self.assertEqual(
            media.apply_updates(RECORDS[1:5], [{'sku': 'SKU-6325', 'price_cents': 15600}, {'sku': 'SKU-0000', 'variants': 1}]),
            [{'brand': 'north',
              'category': 'tools',
              'price_cents': 9200,
              'sku': 'SKU-4617',
              'stage': 'paused',
              'variants': 3},
             {'brand': 'keystone',
              'category': 'tools',
              'price_cents': 27099,
              'sku': 'SKU-4906',
              'stage': 'retired',
              'variants': 1},
             {'brand': 'orbit',
              'category': 'garden',
              'price_cents': 15600,
              'sku': 'SKU-6325',
              'stage': 'draft',
              'variants': 4},
             {'brand': 'orbit',
              'category': 'tools',
              'price_cents': 36399,
              'sku': 'SKU-6771',
              'stage': 'draft',
              'variants': 5}],
        )

    def test_skus_by_brand_1(self):
        self.assertEqual(
            media.skus_by_brand(RECORDS[2:9]),
            {'keystone': ['SKU-4906', 'SKU-1431', 'SKU-5623'],
             'lumen': ['SKU-3193', 'SKU-5128'],
             'orbit': ['SKU-6325', 'SKU-6771']},
        )

    def test_sku_range_1(self):
        self.assertEqual(
            media.sku_range(RECORDS[3:8]),
            {'first': 'SKU-1431', 'last': 'SKU-6771'},
        )

    def test_sku_range_2(self):
        self.assertEqual(
            media.sku_range([]),
            {},
        )

    def test_move_paused_to_retired_1(self):
        self.assertEqual(
            media.move_paused_to_retired(RECORDS[2:7], True),
            [],
        )

    def test_move_paused_to_retired_2(self):
        self.assertEqual(
            media.move_paused_to_retired(RECORDS[3:8], False),
            [],
        )

    def test_count_in_stage_1(self):
        self.assertEqual(
            media.count_in_stage(RECORDS[0:7], 'retired'),
            2,
        )

    def test_find_product_1(self):
        self.assertEqual(
            media.find_product(RECORDS[0:6], 'SKU-6771'),
            {'brand': 'orbit',
             'category': 'tools',
             'price_cents': 36399,
             'sku': 'SKU-6771',
             'stage': 'draft',
             'variants': 5},
        )

    def test_find_product_2(self):
        self.assertEqual(
            media.find_product(RECORDS[0:6], 'SKU-0000'),
            None,
        )


if __name__ == "__main__":
    unittest.main()
