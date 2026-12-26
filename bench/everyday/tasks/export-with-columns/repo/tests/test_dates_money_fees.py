import datetime
import unittest

from shedbook import dates, fees, money
from shedbook.errors import DataError, UsageError
from shedbook.store import Item, Loan, Member

D = datetime.date


class Dates(unittest.TestCase):
    def test_a_loan_ends_on_a_day_when_the_desk_is_open(self):
        self.assertEqual(dates.due_date(D(2026, 4, 1), 7), D(2026, 4, 8))
        self.assertEqual(dates.due_date(D(2026, 4, 1), 8), D(2026, 4, 11))
        self.assertEqual(dates.due_date(D(2026, 4, 1), 11), D(2026, 4, 15))

    def test_the_week_starts_on_monday(self):
        self.assertEqual(dates.monday_of(D(2026, 4, 19)), D(2026, 4, 13))
        self.assertEqual(dates.monday_of(D(2026, 4, 13)), D(2026, 4, 13))

    def test_a_date_on_the_command_line(self):
        self.assertEqual(dates.from_option(" 2026-04-18", "--since"), D(2026, 4, 18))
        for text in ("18.4.2026", "2026-02-30", ""):
            with self.assertRaisesRegex(UsageError, "^--since: "):
                dates.from_option(text, "--since")

    def test_an_empty_date(self):
        self.assertIsNone(dates.parse(""))
        self.assertEqual(dates.show(None), "")


class Money(unittest.TestCase):
    def test_pounds_and_pence(self):
        for text, pence in (("12.50", 1250), ("0.05", 5), ("7", 700), ("", 0)):
            self.assertEqual(money.parse(text), pence)

    def test_what_is_no_amount(self):
        for text in ("12,50", "1.5", "-3.00", "£4"):
            with self.assertRaises(DataError):
                money.parse(text)

    def test_two_decimals_always(self):
        self.assertEqual([money.show(pence) for pence in (0, 5, 80, 1250)], ["0.00", "0.05", "0.80", "12.50"])


DUE = D(2026, 3, 11)


def fee(days, kind="standard", deposit=5000, back=True):
    item = Item("T001", "Cordless drill", "drills", "A1", "good", 8500, deposit, D(2020, 3, 14), "", "")
    member = Member("M001", "Hester Mossop", kind, D(2019, 5, 18), "", "", "")
    day = DUE + datetime.timedelta(days=days)
    return fees.fee(Loan("L0001", "T001", "M001", D(2026, 3, 4), DUE, day if back else None), member, item, day)


class Fees(unittest.TestCase):
    def test_three_days_cost_nothing(self):
        self.assertEqual([fee(days) for days in (-2, 0, 1, 3)], [0, 0, 0, 0])

    def test_from_the_fourth_day_all_of_them_count(self):
        self.assertEqual([fee(4, kind) for kind in ("standard", "concession", "group")], [80, 40, 200])

    def test_never_more_than_the_deposit(self):
        self.assertEqual(fee(40, deposit=500), 500)
        self.assertEqual(fee(40, deposit=0), 0)

    def test_a_loan_that_is_still_out_counts_to_today(self):
        self.assertEqual(fee(10, back=False), 200)
