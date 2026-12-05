"""Tests for the records."""
import unittest

from coupons.models import Coupon, Redemption


class CouponTest(unittest.TestCase):
    def test_round_trip(self):
        coupon = Coupon.from_dict({"coupon_id": "cou_1", "unknown": 1})
        self.assertEqual(Coupon.from_dict(coupon.to_dict()), coupon)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Coupon("cou_1").is_final())


class RedemptionTest(unittest.TestCase):
    def test_round_trip(self):
        redemption = Redemption.from_dict({"redemption_id": "red_1", "unknown": 1})
        self.assertEqual(Redemption.from_dict(redemption.to_dict()), redemption)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Redemption("red_1").is_final())


if __name__ == "__main__":
    unittest.main()
