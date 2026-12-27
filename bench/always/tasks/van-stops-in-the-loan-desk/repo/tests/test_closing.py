from tests.support import DeskTest


class ClosingDays(DeskTest):
    def test_loans_move_on(self):
        self.do("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.do("lend", "T2", "R2", "--at", "HOL", "--on", "2027-01-12")
        self.do("lend", "F1", "R2", "--at", "TAR", "--on", "2027-01-12")
        self.assertEqual(self.do("close", "2027-02-02", "storm"), "closed on 2027-02-02, 2 loans moved")
        self.assertEqual(self.do("overdue", "2027-03-01").splitlines(),
                         ["F1  R2  Jonna Petterdale  due 2027-01-19", "T1  R1  Ivo Crannage  due 2027-02-03",
                          "T2  R2  Jonna Petterdale  due 2027-02-03"])

    def test_one_branch(self):
        self.do("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.assertEqual(self.do("close", "2027-02-02", "pipe", "--branch", "HOL"), "closed on 2027-02-02, 0 loans moved")
        self.refused("close", "2027-02-02", "pipe", "--branch", "HOL")
        self.assertEqual(self.do("close", "2027-02-02", "storm"), "closed on 2027-02-02, 1 loans moved")
        self.refused("close", "2027-02-02", "storm")
        self.refused("close", "2027-02-30", "storm")

    def test_holds_are_kept_longer(self):
        self.do("hold", "T1", "R2", "--pickup", "TAR", "--on", "2027-01-12")
        self.do("close", "2027-01-15", "pipe", "--branch", "TAR")
        self.assertEqual(self.do("holds", "TAR"), "1  ready  T1  R2  until 2027-01-21")
