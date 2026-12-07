"""Tests for the records."""
import unittest

from orders.models import Order, Rma


class OrderTest(unittest.TestCase):
    def test_round_trip(self):
        order = Order.from_dict({"order_id": "ord_1", "unknown": 1})
        self.assertEqual(Order.from_dict(order.to_dict()), order)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Order("ord_1").is_final())


class RmaTest(unittest.TestCase):
    def test_round_trip(self):
        rma = Rma.from_dict({"rma_id": "rma_1", "unknown": 1})
        self.assertEqual(Rma.from_dict(rma.to_dict()), rma)

    def test_a_new_record_is_not_final(self):
        self.assertFalse(Rma("rma_1").is_final())


if __name__ == "__main__":
    unittest.main()
