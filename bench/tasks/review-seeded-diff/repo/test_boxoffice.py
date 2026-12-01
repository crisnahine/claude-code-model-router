import unittest

from api import Api
from store import Store

ROOT = {"name": "root", "admin": True}
ANN = {"name": "ann", "admin": False}
NOW = 1_700_000_000_000
DAY = 24 * 60 * 60 * 1000


class BoxOfficeTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.store.add_user("root", admin=True)
        self.store.add_user("ann")
        self.api = Api(self.store)
        body = {"name": "Gig", "capacity": 3, "price": 2000, "starts_at": NOW + 7 * DAY}
        status, made = self.api.handle("POST", "/events", ROOT, body, NOW)
        self.assertEqual(status, 201)
        self.event = made["id"]

    def sell(self, qty, holder="ann"):
        return self.api.handle("POST", f"/events/{self.event}/door-sales", ROOT, {"qty": qty, "holder": holder}, NOW)

    def test_a_door_sale_issues_tickets_and_counts_the_seats(self):
        status, sold = self.sell(2)
        self.assertEqual((status, len(sold["tickets"])), (201, 2))
        status, event = self.api.handle("GET", f"/events/{self.event}", None, {}, NOW)
        self.assertEqual((status, event["seats_left"]), (200, 1))
        status, mine = self.api.handle("GET", "/me/tickets", ANN, {}, NOW)
        self.assertEqual(sorted(t["id"] for t in mine["tickets"]), sorted(sold["tickets"]))

    def test_a_sold_out_event_leaves_the_listing(self):
        self.assertEqual(len(self.api.handle("GET", "/events", None, {}, NOW)[1]["events"]), 1)
        self.assertEqual(self.sell(3)[0], 201)
        self.assertEqual(self.sell(1)[0], 409)
        self.assertEqual(self.api.handle("GET", "/events", None, {}, NOW)[1]["events"], [])

    def test_door_sales_are_for_admins(self):
        status, _ = self.api.handle("POST", f"/events/{self.event}/door-sales", ANN, {"qty": 1, "holder": "ann"}, NOW)
        self.assertEqual(status, 403)
        status, _ = self.api.handle("POST", f"/events/{self.event}/door-sales", None, {"qty": 1, "holder": "ann"}, NOW)
        self.assertEqual(status, 401)

    def test_a_bad_quantity_or_holder_is_a_400(self):
        for qty, holder in ((0, "ann"), (11, "ann"), ("2", "ann"), (1, "nobody")):
            self.assertEqual(self.sell(qty, holder)[0], 400)
        self.assertEqual(self.api.handle("GET", f"/events/{self.event}", None, {}, NOW)[1]["seats_left"], 3)

    def test_the_listing_pages_by_id(self):
        for n in range(4):
            body = {"name": f"Show {n}", "capacity": 5, "price": 1000, "starts_at": NOW + 3 * DAY}
            self.assertEqual(self.api.handle("POST", "/events", ROOT, body, NOW)[0], 201)
        status, first = self.api.handle("GET", "/events", None, {"limit": 3}, NOW)
        status, second = self.api.handle("GET", "/events", None, {"limit": 3, "after": first["next"]}, NOW)
        ids = [e["id"] for e in first["events"] + second["events"]]
        self.assertEqual((len(ids), len(set(ids)), second["next"]), (5, 5, None))


if __name__ == "__main__":
    unittest.main()
