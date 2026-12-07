"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from delivery.handlers.create_route import CreateRouteHandler


class CreateRouteHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("geo", default={"status": "ok"})
        self.ctx.fake_client("orders", default={"status": "ok"})
        self.handler = CreateRouteHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_depot_id_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"route_id": "rou_0001"}))


if __name__ == "__main__":
    unittest.main()
