"""docs/rate-limits.md"""
import unittest

from causeway import admin, clock
from causeway.http import Response
from tests.helpers import NOW, code, gateway, request

FIELDS = ("RateLimit-Scope", "RateLimit-Limit", "RateLimit-Remaining", "RateLimit-Reset")


def shown(response):
    return tuple(response.headers.get(name) for name in FIELDS)


def tile(key, n=0):
    return request(f"/v1/tiles/day/9/{n}/1", key)


class Buckets(unittest.TestCase):
    def test_a_token_is_there_to_the_millisecond(self):
        gate, _ = gateway()
        self.assertEqual([gate.handle(tile("key_em_1", n), NOW).status for n in range(11)], [200] * 10 + [429])
        for later in range(7, 1500, 7):
            self.assertEqual(gate.handle(tile("key_em_1", later), NOW + later).status, 429)
        self.assertEqual(gate.handle(tile("key_em_1", 99), NOW + 1500).status, 200)

    def test_a_refused_request_takes_nothing(self):
        gate, _ = gateway()
        for n in range(30):
            gate.handle(tile("key_dt_1", n), NOW)
        refused = gate.handle(tile("key_dt_1", 30), NOW)
        self.assertEqual((refused.status, code(refused), refused.headers["Retry-After"]), (429, "rate_limited", "1"))
        self.assertEqual(shown(refused), ("key", "30", "0", "14"))
        self.assertEqual(admin.customer_report(gate, "cust_dovetree", NOW)["limits"]["pool"]["remaining"], 40)

    def test_an_organisation_has_one_pool(self):
        gate, _ = gateway()
        gate.handle(tile("key_la_1"), NOW)
        self.assertEqual(shown(gate.handle(tile("key_lb_1", 1), NOW)), ("pool", "10", "8", "3"))

    def test_a_key_that_was_rotated(self):
        gate, _ = gateway()
        gate.handle(tile("key_bh_2"), NOW)
        self.assertEqual(shown(gate.handle(tile("key_bh_3", 1), NOW))[:3], ("key", "30", "28"))

    def test_a_service_that_fails_is_free(self):
        gate, _ = gateway(Response(503))
        self.assertEqual(shown(gate.handle(request("/v1/route", "key_dt_1"), NOW)), ("key", "30", "30", "0"))


class Day(unittest.TestCase):
    def test_the_requests_of_a_day(self):
        gate, _ = gateway()
        start = clock.parse("2027-02-03T23:50:00.000Z")
        for n in range(60):
            self.assertEqual(gate.handle(tile("key_tb_1", n), start + n * 2000).status, 200)
        refused = gate.handle(tile("key_tb_1", 60), start + 120_000)
        self.assertEqual((code(refused), refused.headers["Retry-After"]), ("quota_exhausted", "480"))
        self.assertEqual(gate.handle(tile("key_tb_1", 60), start + 600_000).status, 200)


class Exempt(unittest.TestCase):
    def test_no_headers(self):
        gate, _ = gateway()
        gate.handle(tile("key_dt_1"), NOW)
        for asked in (tile("key_ft_1"), request("/v1/coverage", "key_dt_1"), request("/v1/geocode", "key_ox_migrate")):
            self.assertEqual(shown(gate.handle(asked, NOW)), (None,) * 4)


if __name__ == "__main__":
    unittest.main()
