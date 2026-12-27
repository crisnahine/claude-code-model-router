"""A shop in memory for the tests, with a payment provider that does what it is told."""
import datetime as dt
import unittest

from shop import catalog, clock, db, orders, stock
from shop.gateway import GatewayDeclined, GatewayTimeout
from shop.people import STAFF, SUPERVISOR, Caller, add_customer

START = dt.datetime(2026, 11, 3, 10, 15, tzinfo=dt.timezone.utc)

NELL = Caller("staff-nell", STAFF)
ODO = Caller("staff-odo", SUPERVISOR)


class FakeGateway:
    """Takes every refund. `answers` holds what the next calls get: "timeout", "declined" or "taken"."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def create_refund(self, charge, amount, currency, reference, idempotency_key):
        self.calls.append({"charge": charge, "amount": amount, "currency": currency, "reference": reference})
        answer = self.answers.pop(0) if self.answers else "taken"
        if answer == "timeout":
            raise GatewayTimeout("no answer")
        if answer == "declined":
            raise GatewayDeclined("not refundable")


class ShopCase(unittest.TestCase):
    """Three products with 20 units each, and a customer."""

    def setUp(self):
        clock.freeze(START)
        self.addCleanup(clock.freeze, None)
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        db.migrate(self.conn)
        for sku, title, price in (("KETTLE-1", "Enamel kettle", 3400), ("MUG-7", "Stoneware mug", 1250),
                                  ("LAMP-3", "Desk lamp", 8900)):
            catalog.add(self.conn, sku, title, price, "EUR")
            stock.receive(self.conn, sku, 20, "delivery-1")
        self.customer = add_customer(self.conn, "Ida Brandvold", "ida@brandvold.example")
        self.gateway = FakeGateway()

    def paid_order(self, *basket, **options):
        order_id = orders.place(self.conn, self.customer, list(basket), "EUR", **options)
        orders.mark_paid(self.conn, order_id, f"ch_{order_id}")
        return orders.load(self.conn, order_id)

    def delivered_order(self, *basket, **options):
        order = self.paid_order(*basket, **options)
        orders.mark_dispatched(self.conn, order.id)
        orders.mark_delivered(self.conn, order.id)
        return orders.load(self.conn, order.id)

    def pass_time(self, **delta):
        clock.freeze(clock.now() + dt.timedelta(**delta))
