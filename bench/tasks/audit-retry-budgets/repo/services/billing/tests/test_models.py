"""Tests for the records."""
import unittest

from billing.models import Charge, Credit


class ChargeTest(unittest.TestCase):
    def test_round_trip(self):
        charge = Charge.from_dict({"charge_id": "cha_1", "unknown": 1})
        self.assertEqual(Charge.from_dict(charge.to_dict()), charge)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Charge("cha_1").is_final())


class CreditTest(unittest.TestCase):
    def test_round_trip(self):
        credit = Credit.from_dict({"credit_id": "cre_1", "unknown": 1})
        self.assertEqual(Credit.from_dict(credit.to_dict()), credit)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Credit("cre_1").is_final())


if __name__ == "__main__":
    unittest.main()
