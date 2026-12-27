import unittest

from tests.helpers import school
from termbook import attendance, certificates


def share(school, participant):
    return attendance.of(school, school.participant(participant))


class Attended(unittest.TestCase):
    def test_who_has_no_entry_was_there(self):
        found = share(school(self), "P1")
        self.assertEqual((840, 840, 0, 100), (*found, found.percent))

    def test_entries(self):
        some = school(self, register=["1,P1,absent", "2,P1,late 30", "3,P1,late 46", "4,P1,excused", "8,P1,absent", "1,P3,late 45"])
        # Lesson 8 fell to the closure of 27 May.
        self.assertEqual((780, 570, 2), share(some, "P1"))
        self.assertEqual((840, 795, 0), share(some, "P3"))

    def test_who_came_later(self):
        some = school(self, register=["1,P2,absent", "5,P2,absent"])
        self.assertEqual((600, 510, 1), share(some, "P2"))

    def test_certificate(self):
        some = school(self, register=["1,P1,absent", "3,P3,absent", "5,P3,absent"])
        self.assertEqual("No certificate: Cleo Marchetti attended 78% of EN-A1-01, and 80% are needed.",
                         certificates.certificate(some, some.participant("P3"))[0])
        lines = certificates.certificate(some, some.participant("P1"))
        self.assertEqual(["Ada Fennimore", "from 4 May 2026 to 10 June 2026.", "Attended: 16 of 18 units of 45 minutes (89%)."],
                         [lines[2], lines[4], lines[6]])
