"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from pricing.handlers.create_rule import CreateRuleHandler


class CreateRuleHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("catalog", default={"status": "ok"})
        self.ctx.fake_client("exchange_rates", default={"status": "ok"})
        self.handler = CreateRuleHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_name_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"rule_id": "rul_0001"}))


if __name__ == "__main__":
    unittest.main()
