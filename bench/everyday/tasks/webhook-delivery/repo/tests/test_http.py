from stallbook.http.messages import Request
from tests.helpers import SATURDAY, AppCase


class HttpTest(AppCase):
    def test_a_booking_through_the_api(self):
        market_id, trader_id = self.market(), self.trader()
        status, booking = self.call("POST", "/v1/bookings", {"market_id": market_id, "pitch": "A1", "day": SATURDAY,
                                                             "trader_id": trader_id}, token="c")
        self.assertEqual((status, booking["status"]), (201, "held"))
        self.assertEqual(booking["price"], {"amount": 1950 + 293 + 390 + 320, "currency": "GBP"})
        path = f"/v1/bookings/{booking['id']}"
        self.assertEqual(self.call("POST", path + "/confirm", token="c")[1]["status"], "confirmed")
        self.assertEqual(self.call("POST", path + "/confirm", token="c")[0], 409)
        self.assertEqual(self.call("GET", path, token="v")[1]["status"], "confirmed")

    def test_who_may(self):
        self.assertEqual(self.app.handle(Request("GET", "/v1/markets")).status, 401)
        self.assertEqual(self.call("GET", "/v1/markets", token="nobody")[0], 401)
        self.assertEqual(self.call("GET", "/v1/markets", token="v")[0], 200)
        self.assertEqual(self.call("GET", "/v1/traders", token="v")[0], 403)
        self.assertEqual(self.call("POST", "/v1/webhook-endpoints", {}, token="c")[0], 403)

    def test_errors(self):
        self.assertEqual(self.call("GET", "/v1/nothing")[1]["error"]["code"], "not_found")
        self.assertEqual(self.call("POST", "/v1/traders", {"name": "Ada", "trade": "food"})[1]["error"]["message"],
                         "field 'email' is missing")
        self.assertEqual(self.call("POST", "/v1/traders", {"name": "Ada", "trade": "food", "email": "a@b.example",
                                                           "phone": "1"})[0], 400)
        answer = self.app.handle(Request("POST", "/v1/traders", {}, {"authorization": "bearer c"}, b"[1]"))
        self.assertEqual(answer.status, 400)

    def test_pages(self):
        for number in range(5):
            self.trader(f"Trader {number}", email=f"t{number}@stalls.example")
        _, first = self.call("GET", "/v1/traders", limit="2")
        self.assertEqual(([item["id"] for item in first["items"]], first["next"]),
                         (["TR-000001", "TR-000002"], "TR-000002"))
        _, last = self.call("GET", "/v1/traders", limit="3", after="TR-000002")
        self.assertEqual((len(last["items"]), last["next"]), (3, None))
        for limit in ("0", "201", "ten", "-1"):
            self.assertEqual(self.call("GET", "/v1/traders", limit=limit)[0], 400)
