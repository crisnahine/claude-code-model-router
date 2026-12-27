from tests.support import DeskTest


class Holds(DeskTest):
    def test_ready_when_it_comes_back(self):
        self.do("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.assertEqual(self.do("hold", "T1", "R2", "--pickup", "SKE", "--on", "2027-01-13"), "hold 1")
        self.assertIn("somebody waits", self.refused("renew", "T1", "--on", "2027-01-14"))
        self.assertEqual(self.do("return", "T1", "--at", "TAR", "--on", "2027-01-18"), "for R2 at SKE until 2027-02-04")
        self.assertEqual(self.do("holds", "SKE"), "1  ready  T1  R2  until 2027-02-04")

    def test_ready_at_once(self):
        self.assertEqual(self.do("hold", "T1", "R2", "--pickup", "TAR", "--on", "2027-01-12"), "hold 1 ready until 2027-01-20")
        self.assertIn("kept for R2", self.refused("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-13"))
        self.do("lend", "T1", "R2", "--at", "HOL", "--on", "2027-01-13")
        self.assertEqual(self.do("holds", "TAR"), "")

    def test_first_come(self):
        self.do("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.do("hold", "T1", "R3", "--pickup", "TAR", "--on", "2027-01-13")
        self.do("hold", "T1", "R2", "--pickup", "HOL", "--on", "2027-01-13")
        self.refused("hold", "T1", "R2", "--pickup", "TAR", "--on", "2027-01-14")
        self.refused("hold", "T1", "R1", "--pickup", "TAR", "--on", "2027-01-14")
        self.do("return", "T1", "--at", "TAR", "--on", "2027-01-18")
        self.assertEqual(self.do("nightly", "2027-01-26"), "")
        self.assertEqual(self.do("nightly", "2027-01-27"), "hold 1 lapsed")
        self.assertEqual(self.do("holds", "HOL"), "2  ready  T1  R2  until 2027-02-09")

    def test_cancel(self):
        self.do("hold", "T1", "R2", "--pickup", "TAR", "--on", "2027-01-12")
        self.do("hold", "T1", "R3", "--pickup", "TAR", "--on", "2027-01-12")
        self.assertEqual(self.do("cancel-hold", "1", "--on", "2027-01-14"), "hold 1 cancelled")
        self.assertEqual(self.do("holds", "TAR"), "2  ready  T1  R3  until 2027-01-22")
        self.refused("cancel-hold", "1", "--on", "2027-01-14")
