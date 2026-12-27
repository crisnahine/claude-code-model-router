import unittest

from stacks import dates, stats
from tests.support import LibraryTest


class Stats(LibraryTest):
    def test_never_lent(self):
        self.loan(self.copy(self.title("Mosses"), "E1"), "2020-02-02")
        self.copy(self.title("Owls"), "E2", bought_on="2015-01-01")
        self.assertEqual([r["title"] for r in stats.titles_never_lent(self.conn)], ["Owls"])

    def test_loans_by_branch(self):
        copy = self.copy(self.title(), "E1")
        for day in ("2024-12-31", "2025-01-01", "2025-12-31"):
            self.loan(copy, day, branch="STA")
        self.assertEqual([r["loans"] for r in stats.loans_by_branch(self.conn, 2025)], [0, 0, 0, 2])


class Dates(unittest.TestCase):
    def test_months(self):
        self.assertEqual(dates.months_before("2026-03-31", 1), "2026-02-28")
        self.assertEqual(dates.months_before("2026-01-15", 12), "2025-01-15")
        self.assertEqual(dates.years_before("2024-02-29", 3), "2021-02-28")
