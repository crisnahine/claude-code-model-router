"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from reviews.handlers.create_review import CreateReviewHandler


class CreateReviewHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("accounts", default={"status": "ok"})
        self.ctx.fake_client("orders", default={"status": "ok"})
        self.handler = CreateReviewHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_product_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"review_id": "rev_0001"}))


if __name__ == "__main__":
    unittest.main()
