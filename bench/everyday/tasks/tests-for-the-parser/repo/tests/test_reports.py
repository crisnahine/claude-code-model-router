import datetime
import unittest

from pigeonhole import reports
from tests.helpers import RULES, case, message


class Month(unittest.TestCase):
    def setUp(self):
        late = [message("2026-03-02"), message("2026-03-20", "reply")]
        soon = [message("2026-03-03"), message("2026-03-04", "reply")]
        self.cases = [case("WH-1", tags=["water", "keys"], messages=late), case("WH-2", "2026-03-03", tags=["water"], messages=soon),
                      case("WH-3", "2026-03-31", team="rents", status="waiting"), case("WH-4", "2026-04-01")]

    def test_the_numbers(self):
        numbers = reports.month(self.cases, "2026-03", set(), RULES)
        self.assertEqual(numbers["cases"], 3)
        self.assertEqual(numbers["by_team"], {"office": 2, "rents": 1})
        self.assertEqual(numbers["by_status"], {"open": 2, "waiting": 1})
        self.assertEqual(numbers["in_time"], {"office": [1, 2]})
        self.assertEqual(numbers["tags"], [("water", 2), ("keys", 1)])

    def test_a_month_without_cases(self):
        self.assertEqual(reports.as_text(reports.month(self.cases, "2025-01", set(), RULES)), "2025-01: 0 cases")


class Overdue(unittest.TestCase):
    def test_from_the_day_after_the_last_one(self):
        cases = [case("WH-1", "2026-03-02", team="repairs")]
        self.assertEqual(reports.overdue(cases, datetime.date(2026, 3, 4), set(), RULES), [])
        self.assertEqual(len(reports.overdue(cases, datetime.date(2026, 3, 5), set(), RULES)), 1)

    def test_the_longest_first(self):
        cases = [case("WH-1", "2026-03-03"), case("WH-2", "2026-03-02"), case("WH-3", "2026-03-02", status="waiting")]
        found = reports.overdue(cases, datetime.date(2026, 4, 1), set(), RULES)
        self.assertEqual([late.number for _, late in found], ["WH-2", "WH-1"])
