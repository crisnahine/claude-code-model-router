"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from documents.handlers.create_template import CreateTemplateHandler


class CreateTemplateHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("accounts", default={"status": "ok"})
        self.ctx.fake_client("mail_relay", default={"status": "ok"})
        self.ctx.fake_client("object_store", default={"status": "ok"})
        self.handler = CreateTemplateHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_name_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"template_id": "tem_0001"}))


if __name__ == "__main__":
    unittest.main()
