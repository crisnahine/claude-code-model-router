from tests.support import DeskTest

TIMETABLE = """stop,name,first_visit,every_weeks,arrives,leaves
WIL,Willowmere Green,2027-01-12,2,10:00,10:40
FER,"Fernacre, chapel",2027-01-12,1,11:15,12:00
"""


class MobileLibrary(DeskTest):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.do("import-stops", self.timetable(TIMETABLE)), "2 stops added")

    def timetable(self, text):
        path = self.folder / "stops.csv"
        path.write_text(text, encoding="utf-8")
        return str(path)

    def days(self, stop, since, count):
        return [line[:10] for line in self.do("visits", stop, "--from", since, "--count", str(count)).splitlines()]

    def test_a_wrong_line_refuses_the_file(self):
        good = "NEW,Newbiggin,2027-02-02,1,10:00,10:30\n"
        for bad in ("TAR,x,2027-02-02,1,10:00,10:30", "WIL,x,2027-02-02,1,10:00,10:30", "abc,x,2027-02-02,1,10:00,10:30",
                    "ABC,x,2027-02-30,1,10:00,10:30", "ABC,x,2027-02-02,9,10:00,10:30", "ABC,x,2027-02-02,1,10:00,09:30"):
            self.refused("import-stops", self.timetable(TIMETABLE.splitlines()[0] + "\n" + good + bad + "\n"))
            self.refused("visits", "NEW", "--from", "2027-02-01")

    def test_visits(self):
        self.assertEqual(self.do("visits", "WIL", "--from", "2027-01-13", "--count", "1"), "2027-01-26  10:00-10:40")
        self.assertEqual(len(self.days("WIL", "2027-01-13", 6)), 6)
        self.do("close", "2027-01-26", "snow")
        self.do("close", "2027-02-02", "pipe", "--branch", "TAR")
        self.assertEqual(self.days("WIL", "2027-01-13", 2), ["2027-02-09", "2027-02-23"])
        self.assertEqual(self.days("FER", "2027-01-13", 3), ["2027-01-19", "2027-02-02", "2027-02-09"])

    def test_moved_and_cancelled(self):
        self.do("close", "2027-01-26", "snow")
        self.refused("move-visit", "FER", "2027-02-02", "2027-01-26")
        self.refused("move-visit", "FER", "2027-02-02", "2027-02-09")
        self.refused("cancel-visit", "WIL", "2027-02-02")
        self.do("move-visit", "WIL", "2027-01-26", "2027-01-28")
        self.do("move-visit", "WIL", "2027-01-28", "2027-01-29")
        self.do("cancel-visit", "WIL", "2027-02-09")
        self.assertEqual(self.days("WIL", "2027-01-13", 2), ["2027-01-29", "2027-02-23"])

    def test_due_when_the_van_comes(self):
        self.refused("lend", "T1", "R1", "--at", "WIL", "--on", "2027-01-13")
        self.assertEqual(self.do("lend", "T1", "R1", "--at", "WIL", "--on", "2027-01-12"), "due 2027-02-09")
        self.assertEqual(self.do("renew", "T1", "--on", "2027-02-01"), "due 2027-02-23")
        self.refused("return", "T1", "--at", "FER", "--on", "2027-01-20")
        self.do("return", "T1", "--at", "SKE", "--on", "2027-01-20")

    def test_loans_move_with_the_timetable(self):
        self.do("lend", "T1", "R1", "--at", "WIL", "--on", "2027-01-12")
        self.assertEqual(self.do("move-visit", "WIL", "2027-02-09", "2027-02-04"),
                         "WIL visited on 2027-02-04 instead of 2027-02-09, 1 loans moved")
        self.assertEqual(self.do("loans", "R1"), "T1  due 2027-02-23  Title of T1")
        self.assertEqual(self.do("cancel-visit", "WIL", "2027-02-23"), "WIL not visited on 2027-02-23, 1 loans moved")
        self.assertEqual(self.do("close", "2027-03-09", "snow"), "closed on 2027-03-09, 1 loans moved")
        self.assertEqual(self.do("loans", "R1"), "T1  due 2027-03-23  Title of T1")

    def test_holds_wait_for_two_visits(self):
        self.assertEqual(self.do("hold", "T1", "R2", "--pickup", "WIL", "--on", "2027-01-12"), "hold 1 ready until 2027-02-09")
        self.do("cancel-visit", "WIL", "2027-01-26")
        self.assertEqual(self.do("holds", "WIL"), "1  ready  T1  R2  until 2027-02-23")
        self.do("move-visit", "WIL", "2027-02-23", "2027-02-11")
        self.assertEqual(self.do("nightly", "2027-02-12"), "hold 1 lapsed")

    def test_letters(self):
        self.do("lend", "T1", "R1", "--at", "WIL", "--on", "2027-01-12")
        for day, which in (("2027-02-16", ""), ("2027-02-24", "first"), ("2027-03-09", ""), ("2027-03-24", "last")):
            self.assertEqual(self.do("letters", day), which and f"{which}  T1  R1  Ivo Crannage  due 2027-02-09")

    def test_sheet(self):
        self.do("lend", "F1", "R1", "--at", "WIL", "--on", "2027-01-12")
        self.do("hold", "T2", "R2", "--pickup", "WIL", "--on", "2027-01-25")
        self.do("hold", "T1", "R2", "--pickup", "WIL", "--on", "2027-01-26")
        self.assertEqual(self.do("van", "2027-01-26").splitlines(),
                         ["10:00-10:40  WIL  Willowmere Green", "  hand out  T2  R2  Jonna Petterdale",
                          "  due back  F1  R1  Ivo Crannage  due 2027-01-26", "11:15-12:00  FER  Fernacre, chapel"])
        self.assertEqual(self.do("van", "2027-01-27"), "no visits on 2027-01-27")

    def test_stops_are_no_branches(self):
        self.refused("add-copy", "T9", "book", "WIL", "Title")
        self.refused("close", "2027-02-02", "x", "--branch", "WIL")
        self.do("lend", "T1", "R1", "--at", "WIL", "--on", "2027-01-12")
        self.assertEqual(len(self.do("branches").splitlines()), 3)
        self.assertEqual(self.do("year", "2027").splitlines()[3:], ["Mobile library  1"])
