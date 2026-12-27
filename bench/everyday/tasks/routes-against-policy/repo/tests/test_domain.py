"""Prices, invoices and figures."""
import datetime as dt
import unittest
from decimal import Decimal

from hire.domain import calendar, figures, ledger, pricing
from hire.http import BadRequest, Conflict
from hire.settings import load

MIXER = {"sku": "MIX-120", "day_rate": "24.00", "value": "310.00"}


def day(text):
    return dt.date.fromisoformat(text)


class Prices(unittest.TestCase):
    def test_weeks(self):
        self.assertEqual([pricing.billable_days(n, 5) for n in (1, 5, 6, 7, 8, 14, 20)], [1, 5, 5, 5, 6, 10, 15])

    def test_discount_runs_out(self):
        discounts = [{"sku": "*", "percent": 5, "until": "2025-12-31", "code": "ALWAYS5"},
                     {"sku": "MIX-120", "percent": 20, "until": "2025-10-10", "code": "MIX20"}]
        before = pricing.quote(MIXER, day("2025-10-10"), day("2025-10-10"), load("development"), discounts)
        after = pricing.quote(MIXER, day("2025-10-11"), day("2025-10-11"), load("development"), discounts)
        self.assertEqual((before["net"], before["discount"]), ("19.20", "MIX20"))
        self.assertEqual((after["net"], after["discount"]), ("22.80", "ALWAYS5"))

    def test_late_fee(self):
        settings = load("development")
        self.assertEqual(pricing.late_fee(day("2025-10-03"), day("2025-10-05"), settings), "36.00")
        self.assertEqual(pricing.late_fee(day("2025-10-03"), day("2025-10-02"), settings), "0.00")


class Dates(unittest.TestCase):
    def test_period(self):
        with self.assertRaises(BadRequest):
            calendar.period("2025-10-10", "2025-10-09", day("2025-10-01"), 90)
        with self.assertRaises(BadRequest):
            calendar.period("2025-10-10", "2026-02-09", day("2025-10-01"), 90)

    def test_touching_hires_clash_on_the_shared_day(self):
        held = [{"id": "b-9", "item_id": "e-1", "status": "out", "start": "2025-10-01", "end": "2025-10-05"}]
        calendar.ensure_free(held, "e-1", day("2025-10-06"), day("2025-10-07"))
        with self.assertRaises(Conflict):
            calendar.ensure_free(held, "e-1", day("2025-10-05"), day("2025-10-07"))


class Money(unittest.TestCase):
    invoice = {"id": "inv-9", "total": "100.00", "status": "sent"}

    def test_states(self):
        paid = {"id": "p-1", "invoice_id": "inv-9", "amount": "100.00", "kind": "payment"}
        back = {"id": "p-2", "invoice_id": "inv-9", "amount": "30.00", "kind": "refund", "refund_of": "p-1"}
        self.assertEqual(ledger.paid_state(self.invoice, []), "sent")
        self.assertEqual(ledger.paid_state(self.invoice, [paid]), "paid")
        self.assertEqual(ledger.balance(self.invoice, [paid, back]), Decimal("30.00"))
        self.assertEqual(ledger.refundable(paid, [paid, back]), Decimal("70.00"))

    def test_figures(self):
        bookings = [{"item_id": "e-1", "status": "returned", "start": "2025-09-29", "end": "2025-10-02"},
                    {"item_id": "e-1", "status": "cancelled", "start": "2025-10-10", "end": "2025-10-12"}]
        self.assertEqual(figures.utilisation([{"id": "e-1", "depot_id": "d-1"}], bookings, "2025-10"),
                         [{"depot_id": "d-1", "items": 1, "days_out": 2, "share": 0.0645}])


if __name__ == "__main__":
    unittest.main()
