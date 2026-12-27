import unittest

from tests.helpers import Clock, call, make_app

SLOT = "mill-20261207T0700"


def place(lane="A", name="Orla Penhallow", born=1988, slot=SLOT):
    return {"slot": slot, "lane": lane, "name": name, "born": born}


class Booking(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.app = make_app(self.clock)

    def code(self, *args, **more):
        status, data = call(self.app, *args, **more)
        return status, data["error"]["code"]

    def test_book_and_read(self):
        status, booking = call(self.app, "POST", "/bookings", place(), who="k")
        self.assertEqual(status, 201)
        self.assertEqual((booking["price_cents"], booking["booked_at"], booking["cancelled_at"]), (480, "2026-12-07T05:00:00Z", None))
        self.assertEqual(call(self.app, "GET", f"/bookings/{booking['id']}", who="o"), (200, booking))

    def test_the_reduced_price(self):
        for born, cents in ((2011, 310), (2010, 480), (1961, 480), (1960, 310)):
            self.assertEqual(call(self.app, "POST", "/bookings", place(born=born), who="k")[1]["price_cents"], cents)

    def test_a_lane_gets_full(self):
        for n in range(6):
            self.assertEqual(call(self.app, "POST", "/bookings", place(name=f"Swimmer {n}"), who="k")[0], 201)
        self.assertEqual(self.code("POST", "/bookings", place(), who="k"), (409, "lane_full"))
        call(self.app, "DELETE", "/bookings/3", who="k")
        self.assertEqual(call(self.app, "POST", "/bookings", place(), who="k")[0], 201)

    def test_what_cannot_be_booked(self):
        self.assertEqual(self.code("POST", "/bookings", place(lane="D"), who="k"), (404, "not_found"))
        self.assertEqual(self.code("POST", "/bookings", place("E", slot="mill-20261208T1900"), who="k"), (409, "club_lane"))
        self.assertEqual(self.code("POST", "/bookings", place(born="1988"), who="k"), (400, "bad_request"))
        self.clock.ahead(hours=2)
        self.assertEqual(self.code("POST", "/bookings", place(), who="k"), (409, "slot_over"))

    def test_cancel_in_time_or_too_late(self):
        for hours, charged in ((0, False), (0.5, True)):
            booking = call(self.app, "POST", "/bookings", place(), who="k")[1]["id"]
            self.clock.ahead(hours=hours)
            status, cancelled = call(self.app, "DELETE", f"/bookings/{booking}", who="k")
            self.assertEqual((status, cancelled["charged"]), (200, charged))
            self.assertEqual(self.code("DELETE", f"/bookings/{booking}", who="k"), (409, "already_cancelled"))

    def test_who_may(self):
        self.assertEqual(self.code("POST", "/bookings", place()), (401, "no_token"))
        self.assertEqual(self.code("POST", "/bookings", place(), who="t"), (403, "not_allowed"))
        self.assertEqual(self.code("POST", "/bookings", place(), who="x"), (401, "no_token"))


if __name__ == "__main__":
    unittest.main()
