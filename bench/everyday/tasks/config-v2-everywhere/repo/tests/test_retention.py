import datetime as dt
import unittest

from jobs import retention

NOW = dt.datetime(2026, 11, 2, 3, 0)


def record(ref, kind, days, account="20000"):
    return {"ref": ref, "kind": kind, "account": account, "created": NOW - dt.timedelta(days=days)}


class RetentionTest(unittest.TestCase):
    def setUp(self):
        self.retention = retention.load("development", environ={})

    def test_photos_go_after_a_month(self):
        self.assertEqual(self.retention.stage(record("R1", "photos", 40), NOW), "delete")
        self.assertEqual(self.retention.stage(record("R1", "photos", 10), NOW), "live")

    def test_an_account_on_hold(self):
        self.assertNotEqual(self.retention.stage(record("R1", "photos", 40, "10112"), NOW), "delete")

    def test_old_records_go_to_the_archive(self):
        self.assertEqual(self.retention.stage(record("R1", "manifests", 200), NOW), "archive")

    def test_the_oldest_go_first(self):
        records = [record("R1", "scans", 100), record("R2", "scans", 300), record("R3", "scans", 5)]
        self.assertEqual(self.retention.tonight(records, NOW), [["R2", "R1"]])

    def test_the_next_run(self):
        self.assertEqual(self.retention.next_run(NOW), dt.datetime(2026, 11, 3, 2, 15))


if __name__ == "__main__":
    unittest.main()
