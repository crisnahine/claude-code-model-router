from tests.support import DeskTest


class Letters(DeskTest):
    def test_two_letters(self):
        self.do("lend", "T2", "R1", "--at", "TAR", "--on", "2027-01-12")
        self.do("lend", "T1", "R2", "--at", "TAR", "--on", "2027-01-12")
        self.do("lend", "F1", "R3", "--at", "TAR", "--on", "2027-01-12")
        self.do("return", "F1", "--at", "TAR", "--on", "2027-01-22")
        for day, which in (("2027-02-09", "first"), ("2027-03-02", "last")):
            self.assertEqual(self.do("letters", day).splitlines(),
                             [f"{which}  T1  R2  Jonna Petterdale  due 2027-02-02",
                              f"{which}  T2  R1  Ivo Crannage  due 2027-02-02"])
        for day in ("2027-01-26", "2027-02-08", "2027-02-10", "2027-03-01"):
            self.assertEqual(self.do("letters", day), "")
