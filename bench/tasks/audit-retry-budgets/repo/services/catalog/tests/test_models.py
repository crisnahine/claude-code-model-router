"""Tests for the records."""
import unittest

from catalog.models import Product, Variant


class ProductTest(unittest.TestCase):
    def test_round_trip(self):
        product = Product.from_dict({"product_id": "pro_1", "unknown": 1})
        self.assertEqual(Product.from_dict(product.to_dict()), product)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Product("pro_1").is_final())


class VariantTest(unittest.TestCase):
    def test_round_trip(self):
        variant = Variant.from_dict({"variant_id": "var_1", "unknown": 1})
        self.assertEqual(Variant.from_dict(variant.to_dict()), variant)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Variant("var_1").is_final())


if __name__ == "__main__":
    unittest.main()
