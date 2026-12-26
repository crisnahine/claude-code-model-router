import datetime

from shedbook.errors import DataError
from shedbook.store import Store
from tests.helpers import ITEMS, LOANS, MEMBERS, ShedCase


class Books(ShedCase):
    def test_reads_every_kind_of_value(self):
        store = Store(self.folder)
        self.assertEqual(store.items["T001"].deposit, 2000)
        self.assertEqual(store.items["T001"].note, "Two batteries, one charger")
        self.assertEqual(store.loans["L0001"].back, datetime.date(2026, 3, 11))
        self.assertIsNone(store.loans["L0004"].back)

    def test_a_book_that_is_saved_is_the_same(self):
        store = Store(self.folder)
        for book, text in (("items", ITEMS), ("members", MEMBERS), ("loans", LOANS)):
            store.save(book)
            self.assertEqual(self.text(f"{book}.csv"), text)

    def test_names_the_line_that_is_wrong(self):
        self.put("items.csv", ITEMS.replace("48.00", "48 pounds"))
        with self.assertRaisesRegex(DataError, r"items\.csv, line 3: .*48 pounds"):
            Store(self.folder)

    def test_a_number_that_is_there_twice(self):
        self.put("members.csv", MEMBERS.replace("M002", "M001"))
        with self.assertRaisesRegex(DataError, r"members\.csv, line 3: M001 is there twice"):
            Store(self.folder)

    def test_the_small_letters_of_a_number(self):
        store = Store(self.folder)
        self.assertEqual(store.item("t002").name, "Step ladder")
        with self.assertRaisesRegex(DataError, "there is no member m009"):
            store.member("m009")

    def test_open_loans(self):
        store = Store(self.folder)
        self.assertEqual(store.open_loan(store.item("T001")).id, "L0004")
        self.assertIsNone(store.open_loan(store.item("T002")))
        self.assertEqual([loan.id for loan in store.open_loans_of(store.member("M002"))], ["L0006"])
        self.assertEqual(store.next_loan_id(), "L0007")
