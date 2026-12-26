import json
import unittest

from causeway import config
from causeway.errors import ConfigError

KEY = {"id": "key_1", "token": "tm_1", "scopes": ["tiles"], "status": "active", "expires": None, "replaces": None}
CUSTOMER = {"id": "cust_1", "name": "One", "plan": "trial", "status": "active", "organisation": None, "keys": [KEY]}


class File:
    """Stands in for a path."""
    name = "customers.json"

    def __init__(self, *customers):
        self.text = json.dumps({"customers": customers})

    def read_text(self, encoding):
        return self.text


class Reading(unittest.TestCase):
    def test_the_config_in_the_repository(self):
        loaded = config.load()
        self.assertEqual((len(loaded.routes), len(loaded.customers)), (32, 20))

    def test_what_can_not_be_right(self):
        for change in ({"plan": "gold"}, {"keys": [KEY, dict(KEY, id="key_2")]}, {"keys": [dict(KEY, replaces="key_9")]}):
            with self.assertRaises(ConfigError):
                config.read_customers(File({**CUSTOMER, **change}))
        self.assertEqual(list(config.read_customers(File(CUSTOMER))), ["cust_1"])


if __name__ == "__main__":
    unittest.main()
