import unittest

import pricing
import retry
import transfers
from api import Api
from gateway import Gateway, GatewayTimeout
from store import Refused, Store

ROOT = {"name": "root", "admin": True}
ANN = {"name": "ann", "admin": False}
BOB = {"name": "bob", "admin": False}
NOW = 1_700_000_000_000
MINUTE = 60 * 1000
DAY = 24 * 60 * MINUTE
STARTS = NOW + 7 * DAY
CARD = "4242424242424242"


class Unreachable(Gateway):
    def charge(self, card, cents, key):
        raise GatewayTimeout("no reply from the card processor")


class OrderTests(unittest.TestCase):
    def setUp(self):
        retry.sleep = lambda seconds: None
        self.store = Store()
        for name in ("root", "ann", "bob"):
            self.store.add_user(name, admin=name == "root")
        self.use(Gateway())
        body = {"name": "Gig", "capacity": 50, "price": 2000, "starts_at": STARTS}
        self.event = self.api.handle("POST", "/events", ROOT, body, NOW)[1]["id"]
        pricing.add_promo(self.store, "TEN", 10, 1)

    def use(self, gw):
        self.gw = gw
        self.api = Api(self.store, gw)

    def order(self, user=ANN, now=NOW, **body):
        body.setdefault("card", CARD)
        return self.api.handle("POST", f"/events/{self.event}/orders", user, body, now)

    def seats_left(self):
        return self.api.handle("GET", f"/events/{self.event}", None, {}, NOW)[1]["seats_left"]

    def tickets(self, user):
        return self.api.handle("GET", "/me/tickets", user, {}, NOW)[1]["tickets"]

    def test_an_order_takes_the_payment_and_issues_the_tickets(self):
        status, order = self.order(qty=2)
        self.assertEqual(status, 201)
        self.assertEqual((order["subtotal"], order["fee"], order["total"]), (4000, 100, 4100))
        self.assertEqual([c["amount"] for c in self.gw.charges.values()], [4100])
        self.assertEqual(self.seats_left(), 48)
        self.assertEqual(len(self.tickets(ANN)), 2)

    def test_a_promo_code_comes_off_before_the_fee_and_runs_out(self):
        status, order = self.order(qty=1, promo="TEN")
        self.assertEqual((status, order["discount"], order["fee"], order["total"]), (201, 200, 45, 1845))
        self.assertEqual(self.order(qty=1, promo="TEN")[0], 409)
        self.assertEqual(self.order(qty=1, promo="NOPE")[0], 400)
        self.assertEqual(self.order(qty=1, promo=7)[0], 400)

    def test_a_lost_reply_is_tried_again_without_a_second_charge(self):
        self.gw.lost_replies = 2
        status, order = self.order(qty=1)
        self.assertEqual((status, order["status"]), (201, "paid"))
        self.assertEqual(len(self.gw.charges), 1)

    def test_a_declined_card_gives_the_seats_back(self):
        status, _ = self.order(qty=3, card="not a card")
        self.assertEqual(status, 402)
        self.assertEqual(self.seats_left(), 50)
        self.assertEqual(self.tickets(ANN), [])

    def test_an_order_with_no_reply_is_paid_once_the_processor_shows_the_charge(self):
        self.gw.lost_replies = 3
        status, order = self.order(qty=1)
        self.assertEqual((status, order["status"]), (202, "pending"))
        later = NOW + 15 * MINUTE
        self.assertEqual(self.api.handle("POST", "/admin/settle-pending", ROOT, {}, later), (200, {"pending": 0}))
        status, seen = self.api.handle("GET", f"/orders/{order['id']}", ANN, {}, later)
        self.assertEqual((status, seen["status"], len(seen["tickets"])), (200, "paid", 1))

    def test_an_order_the_processor_never_saw_lapses(self):
        self.use(Unreachable())
        status, order = self.order(qty=4, promo="TEN")
        self.assertEqual((status, order["status"]), (202, "pending"))
        self.api.handle("POST", "/admin/settle-pending", ROOT, {}, NOW + 14 * MINUTE)
        self.assertEqual(self.store.orders[order["id"]]["status"], "pending")
        self.api.handle("POST", "/admin/settle-pending", ROOT, {}, NOW + 15 * MINUTE)
        self.assertEqual(self.store.orders[order["id"]]["status"], "expired")
        self.assertEqual(self.store.events[self.event]["sold"], 0)
        self.assertEqual(self.store.promos["TEN"]["uses"], 0)

    def test_settling_is_for_admins(self):
        self.assertEqual(self.api.handle("POST", "/admin/settle-pending", ANN, {}, NOW)[0], 403)

    def test_a_refund_cancels_the_tickets_and_frees_the_seats(self):
        _, order = self.order(qty=2)
        self.assertEqual(self.api.handle("DELETE", f"/orders/{order['id']}", BOB, {}, NOW)[0], 403)
        status, _ = self.api.handle("DELETE", f"/orders/{order['id']}", ANN, {}, NOW)
        self.assertEqual(status, 200)
        self.assertEqual(self.seats_left(), 50)
        self.assertEqual(self.tickets(ANN), [])
        self.assertEqual(self.api.handle("DELETE", f"/orders/{order['id']}", ANN, {}, NOW)[0], 409)

    def test_no_refund_once_the_event_is_about_to_start(self):
        _, order = self.order(qty=1)
        status, _ = self.api.handle("DELETE", f"/orders/{order['id']}", ANN, {}, STARTS - MINUTE)
        self.assertEqual(status, 409)

    def test_a_ticket_is_passed_on_with_a_new_code(self):
        _, order = self.order(qty=1)
        ticket = self.tickets(ANN)[0]
        status, got = self.api.handle("POST", f"/orders/{order['id']}/transfer", ANN, {"ticket": ticket["id"], "to": "bob"}, NOW)
        self.assertEqual((status, got["holder"]), (200, "bob"))
        self.assertEqual(self.tickets(ANN), [])
        [moved] = self.tickets(BOB)
        self.assertEqual(moved["id"], ticket["id"])
        self.assertNotEqual(moved["code"], ticket["code"])

    def test_a_transfer_needs_a_ticket_and_a_known_account(self):
        _, order = self.order(qty=1)
        path = f"/orders/{order['id']}/transfer"
        for body in ({"ticket": "1", "to": "bob"}, {"ticket": 1, "to": "nobody"}, {"to": "bob"}):
            self.assertEqual(self.api.handle("POST", path, ANN, body, NOW)[0], 400)
        self.assertEqual(self.api.handle("POST", path, BOB, {"ticket": 1, "to": "bob"}, NOW)[0], 403)

    def test_the_order_history_pages_oldest_first(self):
        made = [self.order(qty=1, now=NOW + n)[1]["id"] for n in range(5)]
        _, first = self.api.handle("GET", "/me/orders", ANN, {"limit": 2}, NOW)
        _, second = self.api.handle("GET", "/me/orders", ANN, {"limit": 2, "after": first["next"]}, NOW)
        _, third = self.api.handle("GET", "/me/orders", ANN, {"limit": 2, "after": second["next"]}, NOW)
        seen = [o["id"] for o in first["orders"] + second["orders"] + third["orders"]]
        self.assertEqual((seen, third["next"]), (made, None))
        self.assertEqual(self.api.handle("GET", "/me/orders", BOB, {}, NOW)[1], {"orders": [], "next": None})

    def test_a_quantity_outside_one_to_ten_is_a_400(self):
        for qty in (0, 11):
            self.assertEqual(self.order(qty=qty)[0], 400)

    def test_online_sales_close_an_hour_before_the_event(self):
        self.assertEqual(self.order(qty=1, now=STARTS - 30 * MINUTE)[0], 409)

    def test_a_ticket_is_passed_on_three_times_at_most(self):
        self.order(qty=1)
        ticket = self.tickets(ANN)[0]["id"]
        for to in ("bob", "ann", "bob"):
            self.assertEqual(transfers.transfer(self.store, ticket, to, NOW)["holder"], to)
        with self.assertRaises(Refused) as caught:
            transfers.transfer(self.store, ticket, "ann", NOW)
        self.assertEqual(caught.exception.status, 409)
        with self.assertRaises(Refused) as caught:
            transfers.transfer(self.store, ticket + 1000, "ann", NOW)
        self.assertEqual(caught.exception.status, 404)

    def test_only_a_paid_order_is_refunded(self):
        self.use(Unreachable())
        _, order = self.order(qty=1)
        self.assertEqual(self.api.handle("DELETE", f"/orders/{order['id']}", ANN, {}, NOW)[0], 409)
        self.assertEqual(self.api.handle("DELETE", "/orders/0123abcd", ANN, {}, NOW)[0], 404)

    def test_a_promo_code_needs_a_percent_and_uses(self):
        for percent, uses in ((0, 1), (101, 1), (10, 0), ("10", 1)):
            with self.assertRaises(ValueError):
                pricing.add_promo(self.store, "BAD", percent, uses)

    def test_the_sales_report_counts_what_was_taken_and_what_went_back(self):
        _, kept = self.order(qty=2)
        _, gone = self.order(user=BOB, qty=1, promo="TEN")
        self.order(qty=1, card="0")
        self.assertEqual(self.api.handle("DELETE", f"/orders/{gone['id']}", BOB, {}, NOW)[0], 200)
        status, report = self.api.handle("GET", f"/admin/events/{self.event}/sales", ROOT, {}, NOW)
        self.assertEqual(status, 200)
        self.assertEqual((report["tickets"], report["taken"], report["pending"]), (2, kept["total"] + gone["total"], 0))
        self.assertEqual(self.api.handle("GET", f"/admin/events/{self.event}/sales", ANN, {}, NOW)[0], 403)
        self.assertEqual(self.api.handle("GET", "/admin/events/999/sales", ROOT, {}, NOW)[0], 404)


if __name__ == "__main__":
    unittest.main()
