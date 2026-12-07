"""Tests for the records."""
import unittest

from payments.models import Payment, Payout


class PaymentTest(unittest.TestCase):
    def test_round_trip(self):
        payment = Payment.from_dict({"payment_id": "pay_1", "unknown": 1})
        self.assertEqual(Payment.from_dict(payment.to_dict()), payment)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Payment("pay_1").is_final())


class PayoutTest(unittest.TestCase):
    def test_round_trip(self):
        payout = Payout.from_dict({"payout_id": "pay_1", "unknown": 1})
        self.assertEqual(Payout.from_dict(payout.to_dict()), payout)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Payout("pay_1").is_final())


if __name__ == "__main__":
    unittest.main()
