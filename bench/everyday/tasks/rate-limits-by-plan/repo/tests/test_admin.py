import json
import unittest

from causeway import admin
from tests.helpers import NOW, gateway, request


class Report(unittest.TestCase):
    def test_a_customer(self):
        gate, _ = gateway()
        for path in ("/v1/styles", "/v1/none", "/v1/account"):
            gate.handle(request(path, "key_ox_2"), NOW)
        found = admin.customer_report(gate, "cust_oxbow", NOW)
        self.assertEqual((found["name"], found["plan"], found["organisation"]), ("Oxbow Canoe Trails", "starter", None))
        self.assertEqual([(k["id"], k["replaces"]) for k in found["keys"]],
                         [("key_ox_1", None), ("key_ox_2", "key_ox_1"), ("key_ox_migrate", None)])
        self.assertEqual(found["recent"], {"requests": 2, "by_status": {"200": 2}, "last": "2027-02-03T07:15:02.250Z"})
        self.assertNotIn("tm_", json.dumps(found))

    def test_a_key_after_its_last_day(self):
        gate, _ = gateway()
        found = admin.customer_report(gate, "cust_inkwell", NOW)
        self.assertEqual([k["status"] for k in found["keys"]], ["active", "active", "active", "expired"])
        with self.assertRaises(KeyError):
            admin.customer_report(gate, "cust_nobody", NOW)


if __name__ == "__main__":
    unittest.main()
