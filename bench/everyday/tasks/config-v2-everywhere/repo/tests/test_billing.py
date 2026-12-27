import datetime as dt
import unittest
from decimal import Decimal

from jobs import billing


class BillingTest(unittest.TestCase):
    def setUp(self):
        self.billing = billing.load("development", environ={})

    def test_an_invoice(self):
        invoice = self.billing.invoice(41, dt.date(2026, 11, 2), [("100.00", "Standard"), ("20.00", "Reduced")])
        self.assertEqual(invoice, {"number": "TP-000041", "net": Decimal("120.00"), "vat": Decimal("21.00"),
                                   "total": Decimal("141.00"), "due": dt.date(2026, 12, 2)})

    def test_a_large_month_has_a_discount(self):
        self.assertEqual(self.billing.discount(Decimal("499.99")), 0)
        self.assertEqual(self.billing.discount(Decimal("12000")), 6)

    def test_a_tiny_month_isn_t_billed(self):
        self.assertIsNone(self.billing.invoice(42, dt.date(2026, 11, 2), [("1.10", "Standard")]))

    def test_paying_late(self):
        due = dt.date(2026, 11, 2)
        self.assertEqual(self.billing.late_fee("200", due, dt.date(2026, 11, 5)), 0)
        self.assertEqual(self.billing.late_fee("200", due, dt.date(2026, 11, 12)), Decimal("14.50"))


if __name__ == "__main__":
    unittest.main()
