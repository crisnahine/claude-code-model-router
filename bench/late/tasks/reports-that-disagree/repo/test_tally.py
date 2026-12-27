import tempfile
import unittest

from tally import Service

MORNING = 1793606400  # 2026-11-02 08:00 UTC
EVENTS = [
    {"id": "p1", "kind": "price", "at": MORNING - 9000, "item": "tea", "price": "2.50"},
    {"id": "p2", "kind": "price", "at": MORNING - 9000, "item": "mug", "price": "8.00"},
    {"id": "s1", "kind": "sale", "at": MORNING, "shop": "12", "item": "tea", "qty": 4},
    {"id": "s2", "kind": "sale", "at": MORNING + 60, "shop": "7", "item": "mug", "qty": 1, "off": "10"},
    {"id": "s3", "kind": "sale", "at": MORNING + 90, "shop": "12", "item": "tea", "qty": 1},
    {"id": "v1", "kind": "void", "at": MORNING + 99, "sale": "s3"},
]
REPORT = {"day": "2026-11-02", "sales": 2, "unpriced": 0, "revenue": 1720, "by_shop": {"12": 1000, "7": 720}, "median": 720,
          "largest": "s1", "top": [["tea", 4], ["mug", 1]]}


class TallyTest(unittest.TestCase):
    def test_a_quiet_day(self):
        with tempfile.TemporaryDirectory() as folder:
            service = Service(folder)
            for event in EVENTS:
                service.take([event])
            self.assertEqual(service.report("2026-11-02"), REPORT)

    def test_a_day_without_sales(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Service(folder).report("2026-11-03")
            self.assertEqual((report["sales"], report["revenue"], report["median"], report["top"]), (0, 0, None, []))


if __name__ == "__main__":
    unittest.main()
