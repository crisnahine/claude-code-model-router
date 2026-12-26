from datetime import date

from daybook import clock, daily, due, export, month, week
from daybook.errors import DaybookError

from .helpers import DataCase


class Reports(DataCase):
    def setUp(self):
        super().setUp()
        # Leipzig is two hours before UTC in July, and its day starts at 4.
        self.web("2026-07-14", "W-1,leipzig,2026-07-14T01:10:00Z,sale,1000", "W-2,phoenix,2026-07-14T19:00:00Z,sale,999",
                 "W-3,leipzig,2026-07-14T19:00:00Z,sale,2140")
        self.web("2026-07-15", "W-4,leipzig,2026-07-15T01:30:00Z,refund,1070", "W-5,leipzig,2026-07-15T11:00:00Z,sale,500")
        self.till("leipzig", "2026-07-14", "03:59:59 T1-1 sale 300", "12:41:07 T1-2 sale 1490", "12:40:50 T2-1 sale 850")
        self.till("leipzig", "2026-07-15", "00:15:00 T1-3 sale 620", "04:00:00 T1-4 sale 700")

    def test_daily(self):
        made = daily.report(self.data, "leipzig", date(2026, 7, 14))
        self.assertEqual([(o["order"], o["placed_at"]) for o in made["orders"]], [
            ("T2-1", "2026-07-14T10:40:50Z"), ("T1-2", "2026-07-14T10:41:07Z"), ("W-3", "2026-07-14T19:00:00Z"),
            ("T1-3", "2026-07-14T22:15:00Z"), ("W-4", "2026-07-15T01:30:00Z")])
        self.assertEqual((made["sales"], made["refunds"], made["gross"]), (4, 1, 4030))
        self.assertEqual(made["vat"], 56 + 97 + 140 + 41 - 70)

    def test_week(self):
        made = week.report(self.data, "leipzig", date(2026, 7, 13))
        self.assertEqual(made["days"][:3], [{"date": "2026-07-13", "sales": 2, "refunds": 0, "gross": 1300},
                                            {"date": "2026-07-14", "sales": 4, "refunds": 1, "gross": 4030},
                                            {"date": "2026-07-15", "sales": 2, "refunds": 0, "gross": 1200}])
        self.assertEqual((len(made["days"]), made["gross"]), (7, 6530))

    def test_month(self):
        made = month.report(self.data, "leipzig", "2026-07")
        self.assertEqual((made["sales"], made["refunds"], made["gross"]), (8, 1, 6530))
        self.assertEqual([(r["bps"], r["gross"]) for r in made["rates"]], [(700, 6530)])
        self.assertEqual(month.report(self.data, "leipzig", "2026-06")["rates"], [])

    def test_export(self):
        rows = export.report(self.data, "leipzig", date(2026, 7, 13), date(2026, 7, 14))
        self.assertEqual([(r["date"], r["order"], r["vat"]) for r in rows], [
            ("2026-07-13", "W-1", 65), ("2026-07-13", "T1-1", 20), ("2026-07-14", "T2-1", 56), ("2026-07-14", "T1-2", 97),
            ("2026-07-14", "W-3", 140), ("2026-07-14", "T1-3", 41), ("2026-07-14", "W-4", -70)])

    def test_due(self):
        def days(moment):
            return due.report(self.data, clock.parse_moment(moment))["days"]
        self.assertEqual(days("2026-07-15T01:59:59Z"), {"leipzig": "2026-07-13", "phoenix": "2026-07-13", "brooklyn": "2026-07-13"})
        self.assertEqual(days("2026-07-15T07:00:00Z"), {"leipzig": "2026-07-14", "phoenix": "2026-07-14", "brooklyn": "2026-07-14"})
        self.assertIsNone(days("2024-02-16T12:00:00Z")["phoenix"])

    def test_before_the_opening(self):
        with self.assertRaisesRegex(DaybookError, "phoenix opened on 2024-02-16"):
            daily.report(self.data, "phoenix", date(2024, 2, 15))
        with self.assertRaises(DaybookError):
            month.report(self.data, "phoenix", "2024-01")
