"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from search.handlers.create_query import CreateQueryHandler


class CreateQueryHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("catalog", default={"status": "ok"})
        self.ctx.fake_client("pricing", default={"status": "ok"})
        self.handler = CreateQueryHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_text_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"query_id": "que_0001"}))


if __name__ == "__main__":
    unittest.main()
