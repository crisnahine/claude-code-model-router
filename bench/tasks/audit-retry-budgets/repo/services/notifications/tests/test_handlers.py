"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from notifications.handlers.create_message import CreateMessageHandler


class CreateMessageHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("accounts", default={"status": "ok"})
        self.ctx.fake_client("documents", default={"status": "ok"})
        self.ctx.fake_client("mail_relay", default={"status": "ok"})
        self.handler = CreateMessageHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_recipient_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"message_id": "mes_0001"}))


if __name__ == "__main__":
    unittest.main()
