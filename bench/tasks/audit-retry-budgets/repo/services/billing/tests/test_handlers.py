"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from billing.handlers.create_charge import CreateChargeHandler


class CreateChargeHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("notifications", default={"status": "ok"})
        self.ctx.fake_client("payments", default={"status": "ok"})
        self.handler = CreateChargeHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_account_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"charge_id": "cha_0001"}))


if __name__ == "__main__":
    unittest.main()
