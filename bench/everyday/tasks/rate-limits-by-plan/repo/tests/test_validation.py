import unittest

from causeway.http import Request
from tests.helpers import NOW, TOKENS, code, gateway, request


class Bodies(unittest.TestCase):
    def test_a_body_that_is_too_large_or_no_json(self):
        gate, services = gateway()
        token = {"Authorization": "Bearer " + TOKENS["key_iw_1"]}
        large = Request("POST", "/v1/matrix", {}, {**token, "Content-Type": "application/json"}, b" " * (1024 * 1024 + 1))
        form = Request("POST", "/v1/matrix", {}, {**token, "Content-Type": "text/plain"}, b"from=1")
        self.assertEqual([code(gate.handle(asked, NOW)) for asked in (large, form)], ["body_too_large", "body_not_json"])
        self.assertEqual(services.calls, [])
        self.assertEqual(gate.handle(request("/v1/matrix", "key_iw_1", "POST", {"from": [1]}), NOW).status, 200)


if __name__ == "__main__":
    unittest.main()
