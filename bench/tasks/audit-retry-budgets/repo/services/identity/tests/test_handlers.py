"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from identity.handlers.create_login import CreateLoginHandler


class CreateLoginHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("mail_relay", default={"status": "ok"})
        self.handler = CreateLoginHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_user_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"login_id": "log_0001"}))


if __name__ == "__main__":
    unittest.main()
