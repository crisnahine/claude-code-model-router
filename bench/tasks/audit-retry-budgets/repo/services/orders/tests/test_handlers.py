"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from orders.handlers.create_rma import CreateRmaHandler


class CreateRmaHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("payments", default={"status": "ok"})
        self.ctx.fake_client("pricing", default={"status": "ok"})
        self.ctx.fake_client("shipping", default={"status": "ok"})
        self.handler = CreateRmaHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_order_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"rma_id": "rma_0001"}))


if __name__ == "__main__":
    unittest.main()
