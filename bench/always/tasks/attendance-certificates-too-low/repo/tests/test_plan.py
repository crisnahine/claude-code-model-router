import unittest
from datetime import date

from tests.helpers import school
from termbook import plan


def lessons(school):
    return plan.lessons(school, school.course("EN-A1-01"))


class Planning(unittest.TestCase):
    def test_a_closure_that_was_known_takes_no_number(self):
        found = lessons(school(self, closures=["2026-05-06,2026-05-11,all,2026-04-01,Holidays"], lessons=3))
        self.assertEqual([(1, date(2026, 5, 4)), (2, date(2026, 5, 13)), (3, date(2026, 5, 18))], [(one.number, one.day) for one in found])
        self.assertTrue(all(one.held for one in found))

    def test_a_later_closure_cancels(self):
        found = lessons(school(self, closures=["2026-05-06,2026-05-11,all,2026-04-02,Flood"], lessons=4))
        self.assertEqual([True, False, False, True], [one.held for one in found])
        self.assertEqual([4, 6, 11, 13], [one.day.day for one in found])
        self.assertEqual("Flood", found[1].closure.reason)

    def test_another_building_stays_open(self):
        self.assertTrue(all(one.held for one in lessons(school(self, closures=["2026-05-04,2026-07-30,quay,2026-04-02,Flood"]))))

    def test_changes(self):
        found = lessons(school(self, closures=["2026-05-06,2026-05-06,mill,2026-05-05,No power", "2026-05-23,2026-05-24,mill,2026-01-08,Fair"],
                               changes=["EN-A1-01,2,moved,2026-05-08,,", "EN-A1-01,3,off,,,", "EN-A1-01,4,teacher,,,M. Ashgrove",
                                        "EN-A1-01,5,moved,2026-05-23,11:30,"]))
        self.assertEqual((date(2026, 5, 8), 600, True), (found[1].day, found[1].start, found[1].held))
        self.assertEqual((False, None), (found[2].held, found[2].closure))
        self.assertEqual("M. Ashgrove", found[3].teacher)
        self.assertEqual((690, False, "Fair"), (found[4].start, found[4].held, found[4].closure.reason))
