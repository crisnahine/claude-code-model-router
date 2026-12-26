import unittest
from datetime import datetime, timezone
from decimal import Decimal

import fakes  # noqa: F401  puts the package on the path
from orders import api
from orders.model import Address, Line, Order

HOME = Address("Noor Velding", "Lindelaan 4", "3511 AB", "Utrecht", "NL")


def order(currency="EUR", total=5985, price=1995, billing=None):
    return Order(id=1, number="T0412207", channel="web", currency=currency, total_minor=total, discount_minor=0,
                 refunded_minor=0, state="paid",
                 state_changed_at=datetime(2026, 11, 28, 9, 14, 2, 511000, tzinfo=timezone.utc),
                 shipping=HOME, billing=billing, lines=[Line("KT-1180", 3, price, Decimal("0.210"))], note=None,
                 created_at=datetime(2026, 11, 28, 9, 11, tzinfo=timezone.utc))


class OrderJson(unittest.TestCase):
    def test_keeps_what_we_promised(self):
        got = api.order_json(order())
        self.assertEqual((got["total"], got["status"], got["status_at"]),
                         ("59.85", "paid", "2026-11-28T09:14:02+00:00"))
        self.assertEqual(got["lines"], [{"sku": "KT-1180", "quantity": 3, "unit_price": "19.95", "vat_rate": "0.210"}])

    def test_bills_to_the_shipping_address_by_default(self):
        self.assertEqual(api.order_json(order())["bill_to"]["street"], "Lindelaan 4")

    def test_yen_have_no_decimals(self):
        self.assertEqual(api.order_json(order("JPY", 2400, 800))["total"], "2400")


class ReadAmount(unittest.TestCase):
    def test_reads_an_amount(self):
        self.assertEqual(api.read_amount("5.00", "EUR"), 500)

    def test_refuses_what_is_not_an_amount(self):
        for bad in (None, 5, "five", "NaN", "5.001"):
            with self.assertRaises(ValueError):
                api.read_amount(bad, "EUR")


if __name__ == "__main__":
    unittest.main()
