import unittest

from coldbook.reports import month
from tests.helpers import store


class Month(unittest.TestCase):
    def setUp(self):
        self.report = month.build(store(), "2026-11")
        self.lines = {line["customer"]: line for line in self.report["customers"]}

    def test_a_line_for_each_payer(self):
        self.assertEqual(["C001", "C002"], [line["customer"] for line in self.report["customers"]])
        self.assertEqual(["Aldermoor Fisheries", "Brannagh Dairies"], [line["name"] for line in self.report["customers"]])

    def test_a_line_in_pounds(self):
        # storage: 2 nights chilled at 48, and 3 nights frozen at 55 for C003
        self.assertEqual({"customer": "C001", "name": "Aldermoor Fisheries", "currency": "GBP", "storage": 96 + 165,
                          "handling": 4 * 310 + 4 * 290 + 310, "jobs": 600, "credits": 250,
                          "total": 261 + 2710 + 600 - 250}, self.lines["C001"])

    def test_a_line_in_euros(self):
        line = self.lines["C002"]
        self.assertEqual("EUR", line["currency"])
        self.assertEqual(1152, line["storage"])  # 10 nights at 50 for 2 positions, at 1.1520
        self.assertEqual(3364, line["handling"])  # 10 at 290, at 1.1600
        self.assertEqual(1183, line["jobs"])
        self.assertEqual(592, line["credits"])
        self.assertEqual(1152 + 3364 + 1183 - 592, line["total"])

    def test_sites_in_pence_without_credits(self):
        self.assertEqual([{"site": "HAR", "storage": 261, "handling": 2710, "jobs": 600, "total": 3571},
                          {"site": "SAL", "storage": 1000, "handling": 2900, "jobs": 1020, "total": 4920}],
                         self.report["sites"])

    def test_not_a_month(self):
        with self.assertRaises(ValueError):
            month.build(store(), "2026-13")
        with self.assertRaises(ValueError):
            month.build(store(), "November")

    def test_a_month_without_charges(self):
        self.assertEqual({"month": "2025-01", "customers": [], "sites": []}, month.build(store(), "2025-01"))

    def test_page(self):
        text = month.page(self.report)
        self.assertIn("Month report, November 2026", text)
        self.assertIn("€51.07", text)
        self.assertIn("£33.21", text)


if __name__ == "__main__":
    unittest.main()
