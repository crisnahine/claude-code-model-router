import unittest

from causeway import clock
from tests.helpers import NOW, TOKENS, code, gateway, request


class Keys(unittest.TestCase):
    def status(self, asked, now=NOW):
        gate, _ = gateway()
        response = gate.handle(asked, now)
        return response.status if response.status == 200 else code(response)

    def test_a_key_works_through_its_last_day(self):
        asked = request("/v1/suggest", "key_iw_4", q="mill")
        self.assertEqual(self.status(asked, clock.parse("2027-01-31T23:59:59.999Z")), 200)
        self.assertEqual(self.status(asked, clock.parse("2027-02-01T00:00:00.000Z")), "key_expired")

    def test_keys_that_can_not_be_used(self):
        self.assertEqual(self.status(request("/v1/styles", "key_qf_old")), "key_revoked")
        self.assertEqual(self.status(request("/v1/styles", "key_gh_1")), "customer_suspended")
        self.assertEqual(self.status(request("/v1/styles", headers={"Authorization": "Bearer tm_none"})), "key_unknown")

    def test_the_key_of_an_image(self):
        self.assertEqual(self.status(request("/v1/tiles/day/3/1/2", key=None, **{"q": "1"})), "key_missing")
        gate, _ = gateway()
        asked = request("/v1/tiles/day/3/1/2")
        asked.query["key"] = TOKENS["key_dt_3"]
        self.assertEqual(gate.handle(asked, NOW).status, 200)


if __name__ == "__main__":
    unittest.main()
