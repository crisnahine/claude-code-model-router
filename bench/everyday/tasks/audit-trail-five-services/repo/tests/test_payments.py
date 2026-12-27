import datetime as dt
import unittest

from kit.errors import Invalid, Refused
from services.payments.bank import BankError, PaperBank
from services.payments.service import create
from tests.helpers import Clock, service, staff, tenant, trail

IMPORT = service("payments.record", name="bank-import")
NIGHTLY = service("payments.collect")


class Grumpy(PaperBank):
    """Says no to one account."""

    def collect(self, sort_code, account_number, holder, amount_pence):
        if account_number == "00000002":
            raise BankError(f"account {account_number} is closed")
        return super().collect(sort_code, account_number, holder, amount_pence)


class PaymentsTest(unittest.TestCase):
    def setUp(self):
        self.bank = Grumpy()
        self.payments = create(":memory:", trail(), self.bank, clock=Clock())
        for number in (1, 2, 3):
            self.payments.open_account(f"T-200{number}", rent_pence=61000, debit_day=2, sort_code="200000",
                                       account_number=f"0000000{number}", holder="A Holder")

    def test_a_payment_and_its_refund(self):
        payment = self.payments.record(IMPORT, "T-2001", 61000, "rent nov M Tarrant")
        self.assertEqual(self.payments.balance(tenant("T-2001"), "T-2001"), 61000)
        self.payments.refund(staff("finance"), payment, 1000, "paid twice")
        self.assertEqual(self.payments.balance(staff("finance"), "T-2001"), 60000)
        self.assertEqual(self.bank.orders, [("pay", "200000", "00000001", "A Holder", 1000)])

    def test_large_refunds(self):
        payment = self.payments.record(IMPORT, "T-2001", 61000, "rent")
        with self.assertRaises(Refused):
            self.payments.refund(staff("finance"), payment, 50001, "moved out")
        self.payments.refund(staff("manager"), payment, 50001, "moved out")
        with self.assertRaises(Invalid):
            self.payments.refund(staff("manager"), payment, 11000, "more than what is left")

    def test_the_rent_run(self):
        result = self.payments.collect_rent(NIGHTLY, dt.date(2026, 11, 2))
        self.assertEqual(result, {"paid": ["T-2001", "T-2003"], "failed": ["T-2002"]})
        self.assertEqual(self.payments.collect_rent(NIGHTLY, dt.date(2026, 11, 2)), {"paid": [], "failed": []})

    def test_bank_details(self):
        self.payments.set_bank_details(tenant("T-2001"), "T-2001", "20-11-22", "1234 5678", "Mo  Tarrant")
        self.assertEqual(self.payments.bank_details(staff("finance"), "T-2001"),
                         {"sort_code": "201122", "account_number": "12345678", "holder": "Mo Tarrant"})
        with self.assertRaises(Refused):
            self.payments.set_bank_details(staff("finance", acting_for="T-2001"), "T-2001", "201122", "12345678", "X")


if __name__ == "__main__":
    unittest.main()
