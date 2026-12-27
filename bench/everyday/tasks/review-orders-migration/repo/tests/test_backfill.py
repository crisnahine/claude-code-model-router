import unittest
from datetime import datetime
from decimal import Decimal

from fakes import FakeCursor, FakeDatabase, FixedClock
from orders.app import assemble
from orders.config import Stage
from orders.jobs import backfill


def old_row(order_id, **changes):
    row = {
        "id": order_id, "currency": "EUR", "carrier_cost": None,
        "total": Decimal("59.850"), "discount": Decimal("0.000"), "refunded": Decimal("0.000"),
        "status": "paid", "status_at": datetime(2026, 11, 28, 10, 14, 2),
        "ship_name": "Noor Velding", "ship_company": None, "ship_street": "Lindelaan 4", "ship_postcode": "3511 AB",
        "ship_city": "Utrecht", "ship_country": "NL",
        "bill_name": None, "bill_company": None, "bill_street": None, "bill_postcode": None, "bill_city": None,
        "bill_country": None,
    }
    return {**row, **changes}


class NewValues(unittest.TestCase):
    def test_amounts_are_in_minor_units(self):
        got = backfill.new_values(old_row(1, total=Decimal("120.500"), discount=Decimal("4.500"), refunded=Decimal("10.250")))
        self.assertEqual((got["total_minor"], got["discount_minor"], got["refunded_minor"]), (12050, 450, 1025))
        self.assertIsNone(got["carrier_cost_cents"])

    def test_an_order_in_yen(self):
        got = backfill.new_values(old_row(1, currency="JPY", total=Decimal("2400.000"), carrier_cost=Decimal("18.900")))
        self.assertEqual((got["total_minor"], got["carrier_cost_cents"]), (2400, 1890))

    def test_the_state_has_its_new_name(self):
        self.assertEqual(backfill.new_values(old_row(1, status="sent"))["state"], "shipped")


class CopyBatch(unittest.TestCase):
    def copy(self, *rows):
        cur = FakeCursor(rows)
        app = assemble(FakeDatabase(cur), Stage.DUAL, FixedClock())
        return backfill.copy_batch(app, 0), cur

    def test_gives_the_last_id(self):
        self.assertEqual(self.copy(old_row(3), old_row(4), old_row(9))[0], 9)

    def test_nothing_left(self):
        self.assertIsNone(self.copy()[0])

    def test_a_billing_row_only_for_an_order_that_has_one(self):
        billed = old_row(4, bill_name="Velding Interieur", bill_street="Handelskade 90", bill_postcode="1019 BR",
                         bill_city="Amsterdam", bill_country="NL")
        _, cur = self.copy(old_row(3), billed)
        kinds = [(p["order_id"], p["kind"]) for _, p in cur.statements("INSERT INTO order_addresses")]
        self.assertEqual(kinds, [(3, "shipping"), (4, "shipping"), (4, "billing")])


if __name__ == "__main__":
    unittest.main()
