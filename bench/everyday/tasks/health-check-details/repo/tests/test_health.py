import unittest

from lanebook import __version__
from tests.helpers import call, make_app


class Health(unittest.TestCase):
    def test_the_process_runs(self):
        self.assertEqual(call(make_app(), "GET", "/health"), (200, {"status": "ok", "version": __version__}))

    def test_nobody_needs_a_token(self):
        self.assertEqual(call(make_app(), "GET", "/health", who="t")[0], 200)


if __name__ == "__main__":
    unittest.main()
