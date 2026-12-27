import datetime as dt
import unittest

from tests.helpers import CATALOG, account, entry
from tollbook import revenue

MONTHLY = account(entry("2026-04-04T09:12:00Z", "start", plan="team", seats=4),
                  entry("2026-05-10T09:12:00Z", "coupon", percent=25),
                  entry("2026-08-10T09:12:00Z", "cancel"))
YEARLY = account(entry("2026-02-04T09:12:00Z", "start", plan="team", seats=1), interval="year")


class Monthly(unittest.TestCase):
    def test_one_account(self):
        self.assertEqual(revenue.monthly(MONTHLY, dt.date(2026, 4, 30), CATALOG)["cents"], 11160)
        self.assertEqual(revenue.monthly(MONTHLY, dt.date(2026, 6, 30), CATALOG)["cents"], 8370)
        self.assertEqual(revenue.monthly(MONTHLY, dt.date(2026, 9, 30), CATALOG)["plan"], None)
        self.assertEqual(revenue.monthly(YEARLY, dt.date(2026, 9, 30), CATALOG)["cents"], 7125)

    def test_by_plan(self):
        self.assertEqual(revenue.by_plan([MONTHLY, YEARLY], dt.date(2026, 4, 30), CATALOG), {"EUR": {"team": 18285}})


if __name__ == "__main__":
    unittest.main()
