import unittest

from causeway.errors import GatewayError
from causeway.router import Router
from tests.helpers import CONFIG


class Routes(unittest.TestCase):
    def setUp(self):
        self.router = Router(CONFIG.routes)

    def test_a_fixed_path_goes_before_a_parameter(self):
        self.assertEqual(self.router.match("GET", "/v1/tiles/day/metadata").path, "/v1/tiles/{style}/metadata")
        self.assertEqual(self.router.match("POST", "/v1/places/query").group, "search")

    def test_a_parameter_is_one_part(self):
        with self.assertRaises(GatewayError) as caught:
            self.router.match("GET", "/v1/exports/7/files")
        self.assertEqual(caught.exception.status, 404)

    def test_the_methods_that_are_possible(self):
        with self.assertRaises(GatewayError) as caught:
            self.router.match("PATCH", "/v1/exports/7")
        self.assertEqual((caught.exception.status, caught.exception.headers["Allow"]), (405, "DELETE, GET"))


if __name__ == "__main__":
    unittest.main()
