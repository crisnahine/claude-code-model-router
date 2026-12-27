from boxoffice import jobs
from tests.support import HouseTest


class QueueTest(HouseTest):
    def join(self, customer, party):
        return self.call("POST", "/performances/1/queue", customer, party=party)["entry"]

    def place(self, customer, entry):
        return self.call("GET", f"/queue/{entry}", customer)

    def give_back(self, *names):
        self.call("POST", f"/orders/{self.order}/returns", 1, seats=list(names))

    def mails(self, address):
        return [row["body"] for row in self.conn.execute("SELECT body FROM outbox WHERE address = ? ORDER BY id", (address,))]

    def test_positions(self):
        first, second = self.join(2, 2), self.join(3, 1)
        self.assertEqual([self.place(2, first)["position"], self.place(3, second)["position"]], [1, 2])
        self.assertEqual(self.answer("POST", "/performances/1/queue", 2, party=1)[0], 409)

    def test_the_size_of_a_party(self):
        for party in (0, 7, "2", None, True):
            self.assertEqual(self.answer("POST", "/performances/1/queue", 2, party=party)[0], 400)

    def test_returned_seats_are_offered(self):
        entry = self.join(2, 2)
        self.give_back("A3", "A4", "A5")
        self.assertEqual(self.place(2, entry), {
            "entry": entry, "performance": 1, "party": 2, "status": "offered", "position": None,
            "offer": {"offer": 1, "seats": ["A3", "A4"], "total": 6000, "expires_at": "2026-12-01T16:00:00Z"},
        })
        self.assertEqual(self.on_sale()[0], "A5")
        self.assertEqual(self.mails("ben@post.example"), [
            "Dear Ben,\n\nWe have A3, A4 for you, for £60.00. They are yours until 1 December, 16:00.\n"])

    def test_a_party_that_does_not_fit_is_passed_over(self):
        big, small = self.join(2, 3), self.join(3, 1)
        self.give_back("A1", "A3", "A4")
        self.assertEqual(self.place(2, big)["position"], 1)
        self.assertEqual(self.place(3, small)["offer"]["seats"], ["A1"])
        self.assertEqual(self.on_sale()[:2], ["A3", "A4"])

    def test_an_offer_is_taken(self):
        entry = self.join(2, 2)
        self.give_back("A1", "A2")
        order = self.call("POST", "/offers/1/take", 2, payment_ref="p-9")["order"]
        self.assertEqual(self.place(2, entry)["status"], "done")
        self.assertEqual(self.call("POST", f"/orders/{order}/returns", 2, seats=["A1"]), {"credit": 2800})
        self.assertEqual(self.answer("POST", "/offers/1/take", 2, payment_ref="p-9")[0], 409)

    def test_a_declined_offer_goes_on(self):
        first, second = self.join(2, 1), self.join(3, 1)
        self.give_back("A1")
        self.call("POST", "/offers/1/decline", 2)
        self.assertEqual(self.place(2, first)["status"], "left")
        self.assertEqual(self.place(3, second)["offer"]["seats"], ["A1"])

    def test_an_offer_runs_out(self):
        entry = self.join(2, 1)
        self.give_back("A1")
        self.set_time("2026-12-01T16:00:00Z")
        jobs.run(self.conn)
        self.assertEqual(self.place(2, entry)["offer"]["offer"], 1)
        self.set_time("2026-12-01T16:01:00Z")
        jobs.run(self.conn)
        self.assertEqual(self.place(2, entry)["offer"]["offer"], 2)
        self.set_time("2026-12-01T20:02:00Z")
        jobs.run(self.conn)
        self.assertEqual(self.place(2, entry)["status"], "left")
        self.assertEqual(self.on_sale()[0], "A1")
        self.assertEqual(len(self.mails("ben@post.example")), 4)

    def test_leaving(self):
        entry = self.join(2, 1)
        self.assertEqual(self.answer("DELETE", f"/queue/{entry}", 3)[0], 404)
        self.call("DELETE", f"/queue/{entry}", 2)
        self.assertEqual(self.place(2, entry)["status"], "left")
        self.assertEqual(self.answer("DELETE", f"/queue/{entry}", 2)[0], 409)
        self.join(2, 2)

    def test_somebody_elses_offer(self):
        entry = self.join(2, 1)
        self.give_back("A1")
        for method, path in (("GET", f"/queue/{entry}"), ("POST", "/offers/1/take"), ("POST", "/offers/1/decline")):
            self.assertEqual(self.answer(method, path, 3, payment_ref="p-9")[0], 404)

    def test_the_last_hours(self):
        self.join(2, 1)
        self.set_time("2026-12-04T17:00:00Z")
        self.give_back("A1")
        self.assertEqual(self.call("GET", "/queue/1", 2)["offer"]["expires_at"], "2026-12-04T18:30:00Z")
        self.set_time("2026-12-04T17:30:00Z")
        self.join(3, 1)
        self.give_back("A2")
        self.assertEqual(self.on_sale()[0], "A2")
