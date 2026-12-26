import datetime as dt
import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from figures import h1_2026  # noqa: E402
from figures.exports import CreditNote, Invoice, Subscription  # noqa: E402

RATES = {("2026-06", "GBP"): Decimal("0.80")}
LAST = dt.date(2026, 6, 30)


def subscription(customer="C-1", period="month", seats=10, price="6", currency="EUR", discount="0",
                 starts=dt.date(2026, 1, 1), ends=None):
    return Subscription(customer, "team", period, seats, Decimal(price), currency, Decimal(discount), starts, ends)


class FirstHalf(unittest.TestCase):
    def test_what_the_board_got(self):
        self.assertEqual(h1_2026.figures(), json.loads((ROOT / "board/2026-q2.json").read_text(encoding="utf-8")))

    def test_recurring_revenue(self):
        rows = [subscription(), subscription(period="year", price="60", discount="20"), subscription(currency="GBP", price="4"),
                subscription(ends=dt.date(2026, 6, 29))]
        self.assertEqual(h1_2026.recurring(rows, RATES, LAST), 60 + 40 + 50)

    def test_a_customer_with_another_plan_has_not_left(self):
        rows = [subscription(ends=dt.date(2026, 5, 4)), subscription(starts=dt.date(2026, 5, 5)),
                subscription("C-2", ends=dt.date(2026, 5, 4))]
        self.assertEqual(h1_2026.churn(rows, dt.date(2026, 3, 31), LAST), 50)

    def test_overdue(self):
        def invoice(number, due, paid=None, status="open"):
            return Invoice(number, "C-1", dt.date(2026, 5, 1), due, "EUR", Decimal(100), Decimal(21), status, paid)
        may, july = dt.date(2026, 5, 15), dt.date(2026, 7, 2)
        rows = [invoice("1", may), invoice("2", may, july, "paid"), invoice("3", may, LAST, "paid"), invoice("4", LAST),
                invoice("5", may, status="void")]
        notes = [CreditNote("1", dt.date(2026, 6, 1), Decimal(10), Decimal("2.1")), CreditNote("2", july, Decimal(9), Decimal(0))]
        got = h1_2026.overdue({i.number: i for i in rows}, notes, {"C-1"}, RATES, LAST)
        self.assertEqual(got, 2 * 121 - Decimal("12.1"))


if __name__ == "__main__":
    unittest.main()
