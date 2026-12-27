from boxoffice import jobs
from tests.support import HouseTest


class SalesTest(HouseTest):
    def test_a_basket_becomes_an_order(self):
        self.assertEqual(self.call("POST", "/performances/1/basket", 2, seats=["B1", "B2"]), {"held_until": "2026-12-01T12:10:00Z"})
        self.assertNotIn("B1", self.on_sale())
        answer = self.call("POST", "/performances/1/orders", 2, seats=["B1", "B2"], payment_ref="p-2")
        self.assertEqual(answer["total"], 6000)

    def test_a_seat_in_another_basket_is_taken(self):
        self.call("POST", "/performances/1/basket", 2, seats=["B1"])
        self.assertEqual(self.answer("POST", "/performances/1/basket", 3, seats=["B2", "B1"])[0], 409)
        self.assertIn("B2", self.on_sale())

    def test_a_basket_runs_out(self):
        self.call("POST", "/performances/1/basket", 2, seats=["B1"])
        self.set_time("2026-12-01T12:10:00Z")
        self.assertEqual(self.answer("POST", "/performances/1/orders", 2, seats=["B1"], payment_ref="p-2")[0], 409)
        self.call("POST", "/performances/1/basket", 3, seats=["B1"])

    def test_the_job_tidies_up_baskets(self):
        self.call("POST", "/performances/1/basket", 2, seats=["B1"])
        self.set_time("2026-12-01T12:10:00Z")
        jobs.run(self.conn)
        row = self.conn.execute("SELECT status, held_by FROM seats WHERE row = 'B' AND number = 1").fetchone()
        self.assertEqual(tuple(row), ("free", None))

    def test_a_sold_seat_is_taken(self):
        self.assertEqual(self.answer("POST", "/performances/1/basket", 2, seats=["A1"]), (409, {"error": "seat A1 is taken"}))

    def test_tickets_come_back_as_credit(self):
        answer = self.call("POST", f"/orders/{self.order}/returns", 1, seats=["A5", "A6"])
        self.assertEqual(answer, {"credit": 5600})
        self.assertEqual(self.customer(1).credit, 5600)
        self.assertEqual(self.on_sale()[:2], ["A5", "A6"])

    def test_a_ticket_comes_back_once(self):
        self.call("POST", f"/orders/{self.order}/returns", 1, seats=["A6"])
        self.assertEqual(self.answer("POST", f"/orders/{self.order}/returns", 1, seats=["A6"])[0], 409)

    def test_somebody_elses_order(self):
        self.assertEqual(self.answer("POST", f"/orders/{self.order}/returns", 2, seats=["A6"])[0], 404)

    def test_nothing_after_the_start(self):
        self.set_time("2026-12-04T19:30:00Z")
        self.assertEqual(self.answer("POST", "/performances/1/basket", 2, seats=["B1"])[0], 409)
        self.assertEqual(self.answer("POST", f"/orders/{self.order}/returns", 1, seats=["A6"])[0], 409)

    def test_what_is_not_a_list_of_seats(self):
        for seats in (None, [], ["B1", "B1"], "B1"):
            self.assertEqual(self.answer("POST", "/performances/1/basket", 2, seats=seats)[0], 400)
