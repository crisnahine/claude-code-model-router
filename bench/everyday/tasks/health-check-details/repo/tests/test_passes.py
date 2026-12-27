import unittest

from tests.helpers import Clock, call, make_app


class Passes(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.app = make_app(self.clock)
        self.card = call(self.app, "POST", "/passes", {"name": "Tamsin Okoro", "born": 1979}, who="o")[1]

    def visit(self):
        return call(self.app, "POST", f"/passes/{self.card['id']}/visits", who="t")

    def test_a_new_pass(self):
        self.assertEqual((self.card["left"], self.card["price_cents"], self.card["visits"]), (10, 4100, []))

    def test_once_a_day(self):
        self.assertEqual(self.visit()[1]["left"], 9)
        self.clock.ahead(hours=18)
        self.assertEqual(self.visit()[1]["error"]["code"], "visited_today")
        self.clock.ahead(hours=1)
        self.assertEqual(self.visit()[1]["visits"], ["2026-12-07", "2026-12-08"])

    def test_ten_visits(self):
        for _ in range(10):
            self.assertEqual(self.visit()[0], 201)
            self.clock.ahead(days=1)
        status, data = self.visit()
        self.assertEqual((status, data["error"]["code"]), (409, "pass_empty"))

    def test_who_may(self):
        self.assertEqual(call(self.app, "POST", "/passes", {"name": "A", "born": 1990}, who="k")[0], 403)
        self.assertEqual(call(self.app, "GET", "/passes/1", who="t")[0], 200)
        self.assertEqual(call(self.app, "GET", "/passes/99", who="t")[0], 404)


if __name__ == "__main__":
    unittest.main()
