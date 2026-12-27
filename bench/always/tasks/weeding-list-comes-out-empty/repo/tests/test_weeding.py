from stacks import holds, weeding
from stacks.errors import StacksError
from tests.support import DAY, LibraryTest


class Weeding(LibraryTest):
    def listed(self, branch="MIL", day=DAY):
        return [c.barcode for c in weeding.candidates(self.conn, branch, day)]

    def test_old_and_unread(self):
        self.copy(self.title(), "E1")
        self.assertEqual(self.listed(), ["E1"])
        self.assertEqual(self.listed("HAR"), [])

    def test_bought_five_years_ago(self):
        title = self.title()
        self.copy(title, "E1", bought_on="2021-10-01")
        self.copy(title, "E2", bought_on="2021-10-02")
        self.assertEqual(self.listed(), ["E1"])

    def test_lent_three_years_ago(self):
        title = self.title()
        self.loan(self.copy(title, "E1"), "2023-10-01")
        self.loan(self.copy(title, "E2"), "2023-10-02")
        self.assertEqual(self.listed(), ["E1"])

    def test_not_on_the_shelf(self):
        title = self.title()
        for n, status in enumerate(["on loan", "set aside", "missing", "withdrawn"]):
            self.copy(title, f"E{n}", status=status)
        self.assertEqual(self.listed(), [])

    def test_titles_to_keep(self):
        self.copy(self.title(keep=1), "E1")
        self.assertEqual(self.listed(), [])

    def test_somebody_waits_for_the_copy(self):
        title = self.title()
        self.copy(title, "E1")
        self.copy(title, "E2")
        hold = holds.place(self.conn, "R402", "HAR", DAY, barcode="E1")
        self.assertEqual(self.listed(), ["E2"])
        holds.cancel(self.conn, hold)
        self.assertEqual(self.listed(), ["E1", "E2"])

    def test_order_of_the_shelves(self):
        self.copy(self.title(call_number="F WEX"), "E1")
        early = self.title(call_number="598.12 ACK")
        self.copy(early, "E3")
        self.copy(early, "E2")
        self.assertEqual(self.listed(), ["E2", "E3", "E1"])

    def test_last_copy(self):
        single, double = self.title(), self.title(call_number="F PES")
        self.copy(single, "E1")
        self.copy(double, "E2")
        self.copy(double, "E3", branch="STA")
        self.assertEqual([c.last_copy for c in weeding.candidates(self.conn, "MIL", DAY)], [True, False])

    def test_withdraw(self):
        self.copy(self.title(), "E1")
        weeding.withdraw(self.conn, "E1")
        self.assertEqual(self.status("E1"), "withdrawn")
        with self.assertRaises(StacksError):
            weeding.withdraw(self.conn, "E1")
