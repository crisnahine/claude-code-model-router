"""A small house to test with, and a clock that stands still."""
import unittest
from unittest import mock

from boxoffice import clock, customers, db
from boxoffice.web import Request, handle

NOON = "2026-12-01T12:00:00Z"


class HouseTest(unittest.TestCase):
    """Performance 1 has the rows A to C with 6 seats each, at 30 pounds. Row A is sold to Ada, who is customer 1."""

    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        db.migrate(self.conn)
        self.set_time(NOON)
        self.conn.executemany(
            "INSERT INTO customers (id, name, email) VALUES (?, ?, ?)",
            [(n, name, f"{name.lower()}@post.example") for n, name in enumerate(("Ada", "Ben", "Cleo", "Dov"), 1)],
        )
        self.conn.execute("INSERT INTO performances VALUES (1, 'The Paper Lighthouse', '2026-12-04T19:30:00Z')")
        self.conn.executemany(
            "INSERT INTO seats (performance_id, row, number, price) VALUES (1, ?, ?, 3000)",
            [(row, number) for row in "ABC" for number in range(1, 7)],
        )
        self.call("POST", "/performances/1/basket", 1, seats=[f"A{n}" for n in range(1, 7)])
        self.order = self.call("POST", "/performances/1/orders", 1, seats=[f"A{n}" for n in range(1, 7)], payment_ref="p-1")["order"]

    def set_time(self, text):
        patch = mock.patch.object(clock, "now", return_value=text)
        patch.start()
        self.addCleanup(patch.stop)

    def answer(self, method, path, customer, **body):
        """The status and the body of the answer."""
        return handle(self.conn, Request(method, path, customer, body))

    def call(self, method, path, customer, **body):
        """The body of an answer that has to be a good one."""
        status, answer = self.answer(method, path, customer, **body)
        self.assertIn(status, (200, 201), answer)
        return answer

    def customer(self, number):
        return customers.load(self.conn, number)

    def on_sale(self):
        return [seat["seat"] for seat in self.call("GET", "/performances/1/seats", 2)["seats"]]
