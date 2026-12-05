"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from ledger.handlers.create_period import CreatePeriodHandler


class CreatePeriodHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("accounts", default={"status": "ok"})
        self.handler = CreatePeriodHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_month_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"period_id": "per_0001"}))


if __name__ == "__main__":
    unittest.main()
