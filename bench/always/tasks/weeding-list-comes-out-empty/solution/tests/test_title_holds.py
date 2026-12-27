from stacks import holds, moves, weeding
from tests.support import DAY, LibraryTest


class HoldsOnTitles(LibraryTest):
    """A hold on a title keeps all copies of that title, and no others."""

    def setUp(self):
        super().setUp()
        self.wanted, self.other = self.title(), self.title("Watching Owls", "598.2 WEX")
        self.copy(self.wanted, "E1")
        self.copy(self.wanted, "E2", branch="OXL")
        self.copy(self.other, "E3")
        for title, barcode in ((self.wanted, "E4"), (self.other, "E5")):
            busy = self.copy(title, barcode, branch="STA")
            for day in ("2026-02-02", "2026-03-02"):
                self.loan(busy, day, branch="STA")

    def weeding(self, branch):
        return [c.barcode for c in weeding.candidates(self.conn, branch, DAY)]

    def moves(self, branch):
        return [m.barcode for m in moves.suggestions(self.conn, branch, DAY)]

    def test_open_hold(self):
        hold = holds.place(self.conn, "R402", "HAR", DAY, title_id=self.wanted)
        for status in holds.OPEN:
            holds.set_status(self.conn, hold, status)
            self.assertEqual((self.weeding("MIL"), self.weeding("OXL")), (["E3"], []))
            self.assertEqual((self.moves("MIL"), self.moves("OXL")), (["E3"], []))

    def test_hold_that_is_over(self):
        hold = holds.place(self.conn, "R402", "HAR", DAY, title_id=self.wanted)
        for status in ("collected", "cancelled", "lapsed"):
            holds.set_status(self.conn, hold, status)
            self.assertEqual((self.weeding("MIL"), self.weeding("OXL")), (["E3", "E1"], ["E2"]))
            self.assertEqual((self.moves("MIL"), self.moves("OXL")), (["E3", "E1"], ["E2"]))
