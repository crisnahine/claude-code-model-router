import unittest

from tests.helpers import NOW, gateway, request

ORIGIN = {"Origin": "https://dovetree.example"}


class Browser(unittest.TestCase):
    def test_a_preflight_is_answered_at_the_door(self):
        gate, services = gateway()
        asked = request("/v1/route", method="OPTIONS", headers={**ORIGIN, "Access-Control-Request-Method": "POST"})
        response = gate.handle(asked, NOW)
        self.assertEqual((response.status, response.headers["Access-Control-Allow-Methods"]), (204, "GET, POST"))
        self.assertEqual(services.calls, [])

    def test_scripts_can_read_the_request_id(self):
        gate, _ = gateway()
        response = gate.handle(request("/v1/styles", "key_dt_1", headers=ORIGIN), NOW)
        self.assertIn("X-Request-Id", response.headers["Access-Control-Expose-Headers"])
        self.assertNotIn("Access-Control-Expose-Headers", gate.handle(request("/v1/styles", "key_dt_1"), NOW).headers)


if __name__ == "__main__":
    unittest.main()
