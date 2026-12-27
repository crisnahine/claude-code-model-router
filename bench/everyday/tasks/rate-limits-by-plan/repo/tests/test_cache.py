import unittest

from causeway.http import Response
from tests.helpers import NOW, TOKENS, gateway, request


class Kept(unittest.TestCase):
    def test_one_answer_for_all_customers_until_its_time_is_up(self):
        gate, services = gateway()
        gate.handle(request("/v1/geocode", "key_dt_1", q="mill lane"), NOW)
        gate.handle(request("/v1/geocode", "key_iw_1", q="mill lane"), NOW + 29_999)
        self.assertEqual(len(services.calls), 1)
        gate.handle(request("/v1/geocode", "key_iw_1", q="mill lane"), NOW + 30_000)
        self.assertEqual(len(services.calls), 2)
        self.assertEqual([line["cached"] for line in gate.log.lines], [False, True, False])

    def test_a_failure_is_not_kept(self):
        gate, services = gateway(Response(500))
        self.assertEqual([gate.handle(request("/v1/styles", "key_dt_1"), NOW).status for _ in range(3)], [500, 200, 200])
        self.assertEqual(len(services.calls), 2)

    def test_the_token_of_an_image_is_not_part_of_the_name(self):
        gate, services = gateway()
        for key in ("key_dt_1", "key_iw_1"):
            asked = request("/v1/tiles/day/3/1/2")
            asked.query["key"] = TOKENS[key]
            gate.handle(asked, NOW)
        self.assertEqual(len(services.calls), 1)


if __name__ == "__main__":
    unittest.main()
