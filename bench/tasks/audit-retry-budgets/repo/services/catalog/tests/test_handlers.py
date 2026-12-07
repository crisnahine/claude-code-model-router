"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from catalog.handlers.create_variant import CreateVariantHandler


class CreateVariantHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("inventory", default={"status": "ok"})
        self.ctx.fake_client("media", default={"status": "ok"})
        self.ctx.fake_client("pricing", default={"status": "ok"})
        self.handler = CreateVariantHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_product_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"variant_id": "var_0001"}))


if __name__ == "__main__":
    unittest.main()
