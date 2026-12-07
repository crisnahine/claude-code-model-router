"""Tests for the request handlers, with fake clients."""
import unittest

from service_base import BadRequest
from service_base.testing import FakeContext, request

from geo.handlers.create_place import CreatePlaceHandler
from geo.handlers.create_zone import CreateZoneHandler


class CreatePlaceHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("address_check", default={"status": "ok"})
        self.ctx.fake_client("maps_api", default={"status": "ok"})
        self.handler = CreatePlaceHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_name_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"place_id": "pla_0001"}))


class CreateZoneHandlerTest(unittest.TestCase):
    def setUp(self):
        self.ctx = FakeContext()
        self.ctx.fake_client("maps_api", default={"status": "ok"})
        self.handler = CreateZoneHandler(self.ctx)

    def test_an_empty_body_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={}))

    def test_a_body_without_name_is_refused(self):
        with self.assertRaises(BadRequest):
            self.handler.handle(request(json={"zone_id": "zon_0001"}))


if __name__ == "__main__":
    unittest.main()
