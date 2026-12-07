"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from shipping.handlers.create_shipment import CreateShipmentHandler


class CreateShipmentHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("delivery", default={"status": "ok"})
        self.ctx.fake_client("geo", default={"status": "ok"})
        self.handler = CreateShipmentHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_order_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"shipment_id": "shi_0001"}))


if __name__ == "__main__":
    unittest.main()
