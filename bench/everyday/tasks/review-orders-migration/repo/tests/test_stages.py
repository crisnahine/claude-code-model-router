import unittest
from decimal import Decimal

from fakes import FakeCursor, FixedClock
from orders import config
from orders.config import Stage
from orders.model import Address, Line, NewOrder
from orders.writer import OrderWriter

HOME = Address("Noor Velding", "Lindelaan 4", "3511 AB", "Utrecht", "NL")
OFFICE = Address("Noor Velding", "Handelskade 90", "1019 BR", "Amsterdam", "NL", company="Velding Interieur")
ORDER = NewOrder("EUR", [Line("KT-1180", 3, 1995, Decimal("0.210")), Line("GD-2044", 1, 450, Decimal("0.090"))],
                 HOME, billing=OFFICE, discount_minor=500)


def insert(stage, order=ORDER, **options):
    cur = FakeCursor([{"value": 412208}], [{"id": 77}])
    order_id = OrderWriter(stage, FixedClock()).insert(cur, order, **options)
    return cur, order_id


class Load(unittest.TestCase):
    def test_the_first_stage_is_the_default(self):
        self.assertIs(config.load({}).stage, Stage.EXPAND)

    def test_the_stage_is_read_from_the_environment(self):
        self.assertIs(config.load({"ORDERS_STAGE": "switch"}).stage, Stage.SWITCH)

    def test_a_typing_mistake_stops_the_process(self):
        with self.assertRaises(ValueError):
            config.load({"ORDERS_STAGE": "swich"})


class Stages(unittest.TestCase):
    def test_what_each_stage_does(self):
        what = {stage.name: (stage.writes_old, stage.writes_new, stage.reads_new) for stage in Stage}
        self.assertEqual(what, {
            "EXPAND": (True, False, False),
            "DUAL": (True, True, False),
            "SWITCH": (True, True, True),
            "CONTRACT": (False, True, True),
        })


class Insert(unittest.TestCase):
    def test_expand_leaves_the_new_columns_alone(self):
        cur, order_id = insert(Stage.EXPAND)
        self.assertEqual(order_id, 77)
        (_, row), = cur.statements("INSERT INTO orders ")
        self.assertEqual(row["number"], "T0412208")
        self.assertEqual((row["total"], row["discount"], row["status"]), (Decimal("59.35"), Decimal("5.00"), "new"))
        self.assertNotIn("total_minor", row)
        self.assertEqual(cur.statements("INSERT INTO order_addresses"), [])

    def test_dual_writes_both(self):
        cur, _ = insert(Stage.DUAL)
        (_, row), = cur.statements("INSERT INTO orders ")
        self.assertEqual((row["total"], row["total_minor"]), (Decimal("59.35"), 5935))
        self.assertEqual((row["status"], row["state"]), ("new", "placed"))
        self.assertEqual([params["kind"] for _, params in cur.statements("INSERT INTO order_addresses")],
                         ["shipping", "billing"])
        self.assertEqual([(p["unit_price"], p["unit_price_minor"]) for _, p in cur.statements("INSERT INTO order_lines")],
                         [(Decimal("19.95"), 1995), (Decimal("4.50"), 450)])

    def test_contract_leaves_the_old_columns_alone(self):
        cur, _ = insert(Stage.CONTRACT)
        (_, row), = cur.statements("INSERT INTO orders ")
        self.assertEqual({name for name in row if name.startswith(("ship_", "bill_")) or name in ("total", "status")},
                         set())

    def test_a_known_reference_stores_nothing_else(self):
        cur = FakeCursor([{"value": 5}], [])
        order = NewOrder("EUR", ORDER.lines, HOME, channel="plinthly", external_ref="100417", state="paid")
        self.assertIsNone(OrderWriter(Stage.DUAL, FixedClock()).insert(cur, order, skip_known=True))
        self.assertEqual(cur.statements("INSERT INTO order_lines"), [])


class Update(unittest.TestCase):
    def test_the_carrier_cost_is_in_euros_in_both(self):
        cur = FakeCursor()
        OrderWriter(Stage.DUAL, FixedClock()).set_carrier(cur, 77, "stelpost", 1240)
        (_, row), = cur.sent
        self.assertEqual((row["carrier_cost"], row["carrier_cost_cents"]), (Decimal("12.40"), 1240))

    def test_a_refund_is_in_the_currency_of_the_order(self):
        cur = FakeCursor()
        OrderWriter(Stage.SWITCH, FixedClock()).set_refunded(cur, 77, "JPY", 1200)
        (_, row), = cur.sent
        self.assertEqual((row["refunded"], row["refunded_minor"]), (Decimal("1200"), 1200))


if __name__ == "__main__":
    unittest.main()
