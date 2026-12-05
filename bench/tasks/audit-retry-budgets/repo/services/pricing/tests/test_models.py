"""Tests for the records."""
import unittest

from pricing.models import Price, Rule


class PriceTest(unittest.TestCase):
    def test_round_trip(self):
        price = Price.from_dict({"price_id": "pri_1", "unknown": 1})
        self.assertEqual(Price.from_dict(price.to_dict()), price)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Price("pri_1").is_final())


class RuleTest(unittest.TestCase):
    def test_round_trip(self):
        rule = Rule.from_dict({"rule_id": "rul_1", "unknown": 1})
        self.assertEqual(Rule.from_dict(rule.to_dict()), rule)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Rule("rul_1").is_final())


if __name__ == "__main__":
    unittest.main()
