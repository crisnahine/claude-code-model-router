import json
import unittest

from causeway.errors import UpstreamError, UpstreamTimeout
from causeway.http import Response
from tests.helpers import NOW, code, gateway, request


class Path(unittest.TestCase):
    def test_a_request_reaches_its_service(self):
        gate, services = gateway()
        response = gate.handle(request("/v1/route", "key_dt_1", start="1,2", end="3,4"), NOW)
        self.assertEqual((response.status, json.loads(response.body)), (200, {"service": "routing"}))
        self.assertEqual(services.calls, [("routing", "/v1/route?end=3%2C4&start=1%2C2")])
        self.assertEqual(response.headers["X-Request-Id"], "r-000001")

    def test_errors_of_the_gateway(self):
        gate, services = gateway()
        for asked, status, name in ((request("/v1/nothing", "key_dt_1"), 404, "route_unknown"),
                                    (request("/v1/geocode", "key_dt_1", "DELETE"), 405, "method_not_allowed"),
                                    (request("/v1/geocode"), 401, "key_missing"),
                                    (request("/v1/geocode", "key_dt_3"), 403, "scope_missing")):
            response = gate.handle(asked, NOW)
            self.assertEqual((response.status, code(response)), (status, name))
        self.assertEqual(services.calls, [])

    def test_a_service_that_fails(self):
        gate, _ = gateway(UpstreamError("down"), UpstreamTimeout("slow"), Response(503, {}, b"busy"))
        seen = [gate.handle(request("/v1/suggest", "key_dt_1"), NOW) for _ in range(3)]
        self.assertEqual([r.status for r in seen], [502, 504, 503])
        self.assertEqual([code(r) for r in seen[:2]], ["upstream_failed", "upstream_timeout"])
        self.assertEqual(seen[2].body, b"busy")

    def test_the_log(self):
        gate, _ = gateway()
        gate.handle(request("/v1/geocode", "key_dt_1", q="high street 4"), NOW)
        gate.handle(request("/healthz"), NOW + 1500)
        first, second = gate.log.lines
        self.assertEqual((first["at"], first["path"], first["customer"], first["key"], first["cached"]),
                         ("2027-02-03T07:15:02.250Z", "/v1/geocode", "cust_dovetree", "key_dt_1", False))
        self.assertEqual((second["at"], second["status"], second["customer"]), ("2027-02-03T07:15:03.750Z", 200, None))


if __name__ == "__main__":
    unittest.main()
