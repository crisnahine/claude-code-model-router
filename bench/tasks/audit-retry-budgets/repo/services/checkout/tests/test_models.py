"""Tests for the records."""
import unittest

from checkout.models import Cart, Session


class CartTest(unittest.TestCase):
    def test_round_trip(self):
        cart = Cart.from_dict({"cart_id": "car_1", "unknown": 1})
        self.assertEqual(Cart.from_dict(cart.to_dict()), cart)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Cart("car_1").is_final())


class SessionTest(unittest.TestCase):
    def test_round_trip(self):
        session = Session.from_dict({"session_id": "ses_1", "unknown": 1})
        self.assertEqual(Session.from_dict(session.to_dict()), session)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Session("ses_1").is_final())


if __name__ == "__main__":
    unittest.main()
