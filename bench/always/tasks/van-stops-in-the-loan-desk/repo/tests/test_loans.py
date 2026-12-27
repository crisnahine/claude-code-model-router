from tests.support import DeskTest


class Loans(DeskTest):
    def test_days_of_each_kind(self):
        for barcode, due in (("T1", "2027-02-02"), ("N1", "2027-01-26"), ("F1", "2027-01-19"), ("M1", "2027-02-09")):
            self.assertEqual(self.do("lend", barcode, "R1", "--at", "TAR", "--on", "2027-01-12"), f"due {due}")

    def test_due_when_the_branch_is_open(self):
        self.assertEqual(self.do("lend", "T1", "R1", "--at", "HOL", "--on", "2027-01-13"), "due 2027-02-03")
        self.do("close", "2027-02-04", "stocktaking", "--branch", "HOL")
        self.assertEqual(self.do("lend", "T2", "R1", "--at", "SKE", "--on", "2027-01-14"), "due 2027-02-04")
        self.do("return", "T2", "--at", "SKE", "--on", "2027-01-15")
        self.assertEqual(self.do("lend", "F1", "R1", "--at", "SKE", "--on", "2027-01-14"), "due 2027-01-21")

    def test_refused(self):
        self.assertIn("closed", self.refused("lend", "T1", "R1", "--at", "HOL", "--on", "2027-01-11"))
        self.assertIn("no copy", self.refused("lend", "T9", "R1", "--at", "TAR", "--on", "2027-01-12"))
        self.assertIn("no branch", self.refused("lend", "T1", "R1", "--at", "XYZ", "--on", "2027-01-12"))
        self.do("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.assertIn("on loan", self.refused("lend", "T1", "R2", "--at", "TAR", "--on", "2027-01-12"))

    def test_renewals(self):
        self.do("lend", "F1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.assertEqual(self.do("renew", "F1", "--on", "2027-01-17"), "due 2027-01-25")
        self.assertIn("any more", self.refused("renew", "F1", "--on", "2027-01-20"))
        self.do("lend", "N1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.refused("renew", "N1", "--on", "2027-01-20")

    def test_a_renewal_never_takes_days_away(self):
        self.do("lend", "T1", "R1", "--at", "HOL", "--on", "2027-01-16")
        for day in ("2027-02-06", "2027-02-10"):
            self.do("close", day, "works", "--branch", "HOL")
        self.assertEqual(self.do("loans", "R1"), "T1  due 2027-02-09  Title of T1")
        self.assertEqual(self.do("renew", "T1", "--on", "2027-01-16"), "due 2027-02-09")

    def test_back_by_the_letterbox(self):
        self.do("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.assertEqual(self.do("return", "T1", "--at", "SKE", "--on", "2027-01-17"), "back on the shelf")
        self.assertEqual(self.do("loans", "R1"), "")

    def test_overdue(self):
        self.do("lend", "T1", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.assertEqual(self.do("overdue", "2027-02-02"), "")
        self.assertEqual(self.do("overdue", "2027-02-03"), "T1  R1  Ivo Crannage  due 2027-02-02")
