import json
from unittest import mock

from shop import config, gateway, orders
from shop.api import auth
from shop.api.app import App
from shop.api.http import Request
from shop.people import add_customer, customer_caller
from tests.support import NELL, ODO, ShopCase


class ApiCase(ShopCase):
    def setUp(self):
        super().setUp()
        self.app = App(self.conn, self.gateway)
        self.ida = auth.issue(self.conn, customer_caller(self.customer))
        other = add_customer(self.conn, "Joss Tarrant", "joss@tarrant.example")
        self.joss = auth.issue(self.conn, customer_caller(other))
        self.nell, self.odo = auth.issue(self.conn, NELL), auth.issue(self.conn, ODO)

    def call(self, method, path, token=None, body=None, **headers):
        if token:
            headers["authorization"] = f"Bearer {token}"
        data = body if isinstance(body, bytes) else b"" if body is None else json.dumps(body).encode()
        response = self.app.handle(Request(method, path, data, headers))
        return response.status, json.loads(response.encoded())


class Orders(ApiCase):
    def test_own_orders_only(self):
        order = self.paid_order(("MUG-7", 1))
        self.assertEqual(self.call("GET", f"/orders/{order.id}", self.ida)[0], 200)
        self.assertEqual(self.call("GET", f"/orders/{order.id}", self.joss)[0], 404)
        self.assertEqual(self.call("GET", f"/orders/{order.id}")[0], 401)

    def test_cancel(self):
        order = self.paid_order(("MUG-7", 1))
        status, data = self.call("POST", f"/orders/{order.id}/cancel", self.ida)
        self.assertEqual((status, data["status"]), (202, "cancel_requested"))

    def test_a_token_runs_out(self):
        self.pass_time(hours=13)
        self.assertEqual(self.call("GET", "/orders", self.ida)[0], 401)


class Refunds(ApiCase):
    def test_a_customer_asks_for_some_units(self):
        order = self.delivered_order(("MUG-7", 4))
        body = {"items": [{"line": order.lines[0].id, "quantity": 1}], "reason": "chipped"}
        status, data = self.call("POST", f"/orders/{order.id}/refunds", self.ida, body)
        self.assertEqual((status, data["status"], data["amount"]), (201, "processing", 1250))
        self.assertNotIn("requested_by", data)
        status, listed = self.call("GET", f"/orders/{order.id}/refunds", self.nell)
        self.assertEqual(listed["refunds"][0]["reason"], "chipped")
        self.assertEqual(self.call("GET", f"/refunds/{data['id']}", self.ida), (200, data))

    def test_not_for_the_order_of_somebody_else(self):
        order = self.delivered_order(("MUG-7", 4))
        self.assertEqual(self.call("POST", f"/orders/{order.id}/refunds", self.joss, {})[0], 404)
        self.assertEqual(self.call("GET", f"/orders/{order.id}/refunds", self.joss)[0], 404)

    def test_items_that_make_no_sense(self):
        order = self.delivered_order(("MUG-7", 4))
        line = order.lines[0].id
        for items in ([], {}, ["x"], [{"line": line}], [{"line": line, "quantity": "2"}], [{"line": line, "quantity": 0}],
                      [{"line": line, "quantity": 1}, {"line": line, "quantity": 1}]):
            self.assertEqual(self.call("POST", f"/orders/{order.id}/refunds", self.ida, {"items": items})[0], 400, items)

    def test_a_supervisor_decides(self):
        order = self.delivered_order(("LAMP-3", 3))
        _, refund = self.call("POST", f"/orders/{order.id}/refunds", self.ida)
        self.assertEqual(refund["status"], "awaiting_approval")
        for token in (self.ida, self.nell):
            self.assertEqual(self.call("POST", f"/refunds/{refund['id']}/approve", token)[0], 403)
        status, data = self.call("POST", f"/refunds/{refund['id']}/approve", self.odo)
        self.assertEqual((status, data["status"], data["decided_by"]), (200, "processing", "staff-odo"))
        self.assertEqual(self.call("POST", f"/refunds/{refund['id']}/reject", self.odo)[0], 409)


class Webhook(ApiCase):
    def test_needs_the_right_signature(self):
        order = self.delivered_order(("MUG-7", 1))
        _, refund = self.call("POST", f"/orders/{order.id}/refunds", self.ida)
        body = json.dumps({"id": "evt_1", "reference": f"refund-{refund['id']}", "status": "succeeded"}).encode()
        with mock.patch.object(config, "PAYWICK_WEBHOOK_SECRET", "s3cret"):
            wrong = self.call("POST", "/webhooks/paywick", body=body, **{"paywick-signature": "00"})
            self.assertEqual(wrong[0], 403)
            signature = gateway.sign(body, "s3cret")
            self.assertEqual(self.call("POST", "/webhooks/paywick", body=body, **{"paywick-signature": signature})[0], 200)
        self.assertEqual(orders.load(self.conn, order.id).status, "refunded")
