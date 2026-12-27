from stacks import holds, moves
from stacks.errors import StacksError
from tests.support import DAY, LibraryTest


class Moves(LibraryTest):
    def setUp(self):
        super().setUp()
        self.book = self.title()
        self.idle = self.copy(self.book, "E1", branch="OXL")
        self.busy = self.copy(self.book, "E2", branch="STA")

    def listed(self):
        return [(m.barcode, m.to, m.loans) for m in moves.suggestions(self.conn, "OXL", DAY)]

    def test_to_where_it_is_lent(self):
        self.loan(self.busy, "2026-05-02", branch="STA")
        self.assertEqual(self.listed(), [])
        self.loan(self.busy, "2026-07-02", branch="STA")
        self.assertEqual(self.listed(), [("E1", "STA", 2)])

    def test_the_busiest_branch(self):
        for day in ("2026-02-02", "2026-03-02"):
            self.loan(self.busy, day, branch="STA")
            self.loan(self.busy, day, branch="MIL")
        self.assertEqual(self.listed(), [("E1", "MIL", 2)])
        self.loan(self.busy, "2026-04-02", branch="STA")
        self.assertEqual(self.listed(), [("E1", "STA", 3)])

    def test_lent_lately_or_waited_for(self):
        for day in ("2026-02-02", "2026-03-02"):
            self.loan(self.busy, day, branch="STA")
        hold = holds.place(self.conn, "R402", "HAR", DAY, barcode="E1")
        self.assertEqual(self.listed(), [])
        holds.cancel(self.conn, hold)
        self.assertEqual(len(self.listed()), 1)
        self.loan(self.idle, "2025-10-02", branch="OXL")
        self.assertEqual(self.listed(), [])

    def test_move(self):
        moves.move(self.conn, "E1", "sta")
        with self.assertRaises(StacksError):
            moves.move(self.conn, "E1", "STA")
