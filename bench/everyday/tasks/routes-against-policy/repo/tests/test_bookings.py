"""The life of a booking, through the API."""
import unittest

from tests.client import JORY, OSRIC, TILDA, Client


class Bookings(unittest.TestCase):
    def setUp(self):
        self.client = Client()

    def book(self, item="e-1", start="2025-10-13", end="2025-10-17", email=TILDA):
        return self.client.call("POST", "/v1/bookings", {"item_id": item, "start": start, "end": end}, email)

    def test_booking_has_a_price(self):
        answer = self.book()
        self.assertEqual(answer.status, 201)
        self.assertEqual(answer.body["quote"]["net"], "120.00")
        self.assertEqual(answer.body["total"], "145.20")
        self.assertEqual(answer.body["customer_id"], "c-1")

    def test_an_item_is_hired_out_once(self):
        self.assertEqual(self.book().status, 201)
        clash = self.book(start="2025-10-17", end="2025-10-20", email=OSRIC)
        self.assertEqual(clash.status, 409)
        self.assertEqual(clash.body["details"], {"first": "2025-10-13", "last": "2025-10-17"})

    def test_the_past_is_closed(self):
        self.assertEqual(self.book(start="2025-10-01", end="2025-10-06").status, 400)

    def test_cancelling_in_time_is_free(self):
        number = self.book().body["id"]
        answer = self.client.call("POST", f"/v1/bookings/{number}/cancel", email=TILDA)
        self.assertEqual((answer.status, answer.body["total"]), (200, "0.00"))

    def test_nobody_cancels_for_another_customer(self):
        self.assertEqual(self.client.call("POST", "/v1/bookings/b-1/cancel", email=OSRIC).status, 403)

    def test_out_and_back(self):
        number = self.book(start="2025-10-03", end="2025-10-03").body["id"]
        out = self.client.call("POST", f"/v1/bookings/{number}/checkout", email=JORY)
        self.assertEqual((out.status, out.body["deposit"]), (200, "77.50"))
        back = self.client.call("POST", f"/v1/bookings/{number}/return", {"damaged": True}, JORY)
        self.assertEqual((back.status, back.body["late_fee"]), (200, "0.00"))
        self.assertEqual(self.client.app.store.equipment.get("e-1")["state"], "repair")

    def test_staff_extend_a_hire(self):
        answer = self.client.call("POST", "/v1/bookings/b-1/extend", {"end": "2025-10-14"}, JORY)
        self.assertEqual((answer.status, answer.body["end"]), (200, "2025-10-14"))


if __name__ == "__main__":
    unittest.main()
