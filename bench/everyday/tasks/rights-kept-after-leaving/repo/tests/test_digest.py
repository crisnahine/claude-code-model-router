import unittest

from gatehouse import digest
from tests.helpers import service


class Mails(unittest.TestCase):
    def test_recipients(self):
        self.assertEqual(digest.recipients(service(), "plans", quiet=["ben"]),
                         ["ann@orlestone.example", "cleo@orlestone.example"])

    def test_mails(self):
        found = digest.mails(service(), ["plans", "safe"])
        self.assertEqual([(m["folder"], m["subject"], len(m["to"])) for m in found],
                         [("plans", "New drawings in Plans", 3), ("safe", "New drawings in Safe", 1)])
        gate = service()
        gate.revoke("person:cleo", "safe")
        self.assertEqual(digest.mails(gate, ["safe"]), [])

    def test_forty_at_a_time(self):
        gate = service()
        for n in range(45):
            gate.directory.put_person(type(gate.directory.person("ann"))(f"x{n:02d}", "X"))
            gate.join(f"x{n:02d}", "site")
        self.assertEqual([len(m["to"]) for m in digest.mails(gate, ["plans"])], [40, 8])


if __name__ == "__main__":
    unittest.main()
