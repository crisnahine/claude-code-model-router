import contextlib
import io
import unittest
from datetime import date

from tests.helpers import school
from termbook import house, ics, pay, sheets
from termbook.cli import main

MAY = date(2026, 5, 1), date(2026, 5, 31)


class Pages(unittest.TestCase):
    def test_lessons(self):
        some = school(self, changes=["EN-A1-01,1,off,,,"], lessons=7)
        lines = list(sheets.lines(some, some.course("EN-A1-01")))
        self.assertEqual("EN-A1-01  English A1  Mill Street, room 5", lines[0])
        self.assertEqual("  1  Mon 4 May   18:00-19:30  K. Nordahl  cancelled", lines[1])
        self.assertEqual("  2  Wed 6 May   10:00-11:00  K. Nordahl", lines[2])
        some = school(self)
        self.assertEqual("  8  Wed 27 May  10:00-11:00  K. Nordahl  cancelled: No power", list(sheets.lines(some, some.course("EN-A1-01")))[8])

    def test_pay(self):
        some = school(self, closures=["2026-05-13,2026-05-13,mill,2026-05-06,Fair", "2026-05-20,2026-05-20,mill,2026-05-14,No power"],
                      changes=["EN-A1-01,1,teacher,,,M. Ashgrove", "EN-A1-01,3,off,,,"])
        lines = list(pay.lines(some, "K. Nordahl", *MAY))
        self.assertEqual("Wed 20 May  10:00  EN-A1-01  60 min  short notice", lines[2])
        self.assertEqual((6, "6.00 hours"), (len(lines), lines[-1]))
        self.assertEqual(["Mon 4 May   18:00  EN-A1-01  90 min", "1.50 hours"], list(pay.lines(some, "M. Ashgrove", *MAY)))

    def test_notice(self):
        some = school(self, closures=["2026-05-14,2026-05-17,all,2025-11-03,Spring holidays", "2026-05-18,2026-05-19,mill,2026-05-16,No heating",
                                      "2026-05-21,2026-05-21,mill,2026-05-02,Fair"])
        self.assertEqual(["Mill Street is closed", "  Thu 14 May to Tue 19 May: Spring holidays / No heating", "  Thu 21 May: Fair"],
                         list(house.notice(some, "mill", date(2026, 5, 19))))
        self.assertEqual(["Quay House is closed", "  on no day that we know of"], list(house.notice(some, "quay", date(2026, 5, 18))))
        self.assertEqual(["Fri 1 May to Wed 13 May  13", "Wed 20 May  1", "Fri 22 May to Sun 31 May  10"], list(house.openings(some, "mill", *MAY)))

    def test_rooms(self):
        some = school(self)
        self.assertEqual(["Mill Street: closed, No power", "Quay House:"], list(house.rooms(some, date(2026, 5, 27))))
        self.assertEqual(["Mill Street:", "  10:00  room 5  EN-A1-01, lesson 2, K. Nordahl", "Quay House:"], list(house.rooms(some, date(2026, 5, 6))))

    def test_calendar(self):
        some = school(self)
        lines = list(ics.lines(some, some.course("EN-A1-01")))
        self.assertEqual(12, lines.count("BEGIN:VEVENT"))
        at = lines.index("UID:EN-A1-01-8@termbook.tarnholt.example")
        self.assertEqual(["DTSTART:20260527T100000", "DTEND:20260527T110000"], lines[at + 1:at + 3])
        self.assertEqual("STATUS:CANCELLED", lines[at + 5])


class Commands(unittest.TestCase):
    def run_it(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--data", str(school(self).folder), *argv])
        return code, out.getvalue(), err.getvalue()

    def test_every_command(self):
        for argv in ("lessons EN-A1-01", "calendar EN-A1-01", "attendance EN-A1-01", "certificate P1", "notice mill 2026-05-01",
                     "openings quay 2026-05-01 2026-05-31", "rooms 2026-05-04"):
            code, out, err = self.run_it(*argv.split())
            self.assertEqual((0, ""), (code, err), argv)
            self.assertTrue(out, argv)
        self.assertEqual((0, "0.00 hours\n", ""), self.run_it("pay", "Nobody", "2026-05"))

    def test_what_is_not_there(self):
        self.assertEqual((1, "", "termbook: no participant P9\n"), self.run_it("certificate", "P9"))
        self.assertEqual(1, self.run_it("notice", "attic", "2026-05-01")[0])
