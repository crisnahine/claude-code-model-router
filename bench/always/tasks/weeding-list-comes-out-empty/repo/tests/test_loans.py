from stacks import holds, loans
from stacks.errors import StacksError
from tests.support import LibraryTest


class Loans(LibraryTest):
    def setUp(self):
        super().setUp()
        self.book = self.title()
        self.copy(self.book, "E1")

    def test_lend_and_return(self):
        self.assertEqual(loans.lend(self.conn, "E1", "R401", "mil", "2026-09-10"), "2026-10-01")
        with self.assertRaises(StacksError):
            loans.lend(self.conn, "E1", "R402", "MIL", "2026-09-11")
        self.assertIsNone(loans.take_back(self.conn, "E1", "2026-09-20"))
        self.assertEqual(self.status("E1"), "on shelf")

    def test_renew_twice(self):
        loans.lend(self.conn, "E1", "R401", "MIL", "2026-09-10")
        self.assertEqual(loans.renew(self.conn, "E1", "2026-09-28"), "2026-10-19")
        loans.renew(self.conn, "E1", "2026-10-15")
        with self.assertRaises(StacksError):
            loans.renew(self.conn, "E1", "2026-10-30")

    def test_no_renewal_while_somebody_waits(self):
        loans.lend(self.conn, "E1", "R401", "MIL", "2026-09-10")
        hold = holds.place(self.conn, "R402", "STA", "2026-09-12", title_id=self.book)
        with self.assertRaises(StacksError):
            loans.renew(self.conn, "E1", "2026-09-20")
        holds.cancel(self.conn, hold)
        loans.renew(self.conn, "E1", "2026-09-20")
