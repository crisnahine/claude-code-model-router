from stacks import holds, loans
from stacks.errors import StacksError
from tests.support import DAY, LibraryTest


class Holds(LibraryTest):
    def setUp(self):
        super().setUp()
        self.book = self.title()
        self.one = self.copy(self.book, "E1")
        self.other = self.copy(self.book, "E2", branch="STA")

    def test_a_title_takes_any_copy(self):
        loans.lend(self.conn, "E2", "R401", "STA", "2026-09-10")
        holds.place(self.conn, "R402", "HAR", "2026-09-12", title_id=self.book)
        hold = loans.take_back(self.conn, "E2", "2026-09-20")
        self.assertEqual((hold["reader"], hold["pickup"]), ("R402", "HAR"))
        self.assertEqual(self.status("E2"), "set aside")

    def test_the_longest_wait_first(self):
        loans.lend(self.conn, "E1", "R401", "MIL", "2026-09-10")
        holds.place(self.conn, "R403", "MIL", "2026-09-13", barcode="E1")
        holds.place(self.conn, "R402", "MIL", "2026-09-12", title_id=self.book)
        self.assertEqual(loans.take_back(self.conn, "E1", "2026-09-20")["reader"], "R402")

    def test_only_the_reader_gets_it(self):
        loans.lend(self.conn, "E1", "R401", "MIL", "2026-09-10")
        holds.place(self.conn, "R402", "MIL", "2026-09-12", title_id=self.book)
        loans.take_back(self.conn, "E1", "2026-09-20")
        with self.assertRaises(StacksError):
            loans.lend(self.conn, "E1", "R403", "MIL", "2026-09-21")
        self.assertEqual(loans.lend(self.conn, "E1", "R402", "MIL", "2026-09-21"), "2026-10-12")

    def test_not_twice(self):
        holds.place(self.conn, "R402", "MIL", DAY, title_id=self.book)
        with self.assertRaises(StacksError):
            holds.place(self.conn, "R402", "HAR", DAY, title_id=self.book)
        holds.place(self.conn, "R402", "HAR", DAY, barcode="E1")

    def test_at_branch(self):
        holds.place(self.conn, "R402", "HAR", "2026-09-12", title_id=self.book)
        holds.place(self.conn, "R403", "HAR", "2026-09-11", barcode="E2")
        rows = holds.at_branch(self.conn, "HAR")
        self.assertEqual([(r["reader"], r["barcode"], r["title"]) for r in rows],
                         [("R403", "E2", "The Salt Harbour"), ("R402", None, "The Salt Harbour")])
