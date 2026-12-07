"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from payments.handlers.create_payment import CreatePaymentHandler


class CreatePaymentHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("exchange_rates", default={"status": "ok"})
        self.ctx.fake_client("fraud", default={"status": "ok"})
        self.handler = CreatePaymentHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_order_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"payment_id": "pay_0001"}))


if __name__ == "__main__":
    unittest.main()
