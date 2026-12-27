import unittest

from kit.errors import Invalid, NotFound, Refused
from services.repairs.service import create
from tests.helpers import Clock, contractor, staff, tenant, trail


class RepairsTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.repairs = create(":memory:", trail(), clock=self.clock)
        self.office = staff("agent")
        self.job = self.repairs.open(tenant("T-2001"), "T-2001", "The boiler is cold", "urgent", "4711")

    def test_the_way_of_a_ticket(self):
        self.repairs.assign(self.office, self.job, "C-31")
        self.assertEqual(self.repairs.ticket(self.office, self.job)["status"], "assigned")
        self.repairs.set_status(contractor("C-31"), self.job, "in_progress")
        self.repairs.set_status(contractor("C-31"), self.job, "fixed")
        self.clock.move(days=31)
        self.assertEqual(self.repairs.close_stale(self.office), [self.job])
        ticket = self.repairs.ticket(self.office, self.job)
        self.assertEqual((ticket["status"], ticket["has_access_code"]), ("closed", False))

    def test_who_gets_the_access_code(self):
        self.repairs.assign(self.office, self.job, "C-31")
        self.assertEqual(self.repairs.access_code(contractor("C-31"), self.job), "4711")
        for caller in (contractor("C-32"), tenant("T-2002")):
            with self.assertRaises(Refused):
                self.repairs.access_code(caller, self.job)

    def test_steps_that_don_t_exist(self):
        with self.assertRaises(Invalid):
            self.repairs.set_status(self.office, self.job, "fixed")
        with self.assertRaises(NotFound):
            self.repairs.set_status(self.office, "J-9", "closed")

    def test_notes(self):
        self.repairs.add_note(tenant("T-2001"), self.job, "It is worse now")
        self.assertEqual([note["text"] for note in self.repairs.ticket(self.office, self.job)["notes"]],
                         ["It is worse now"])


if __name__ == "__main__":
    unittest.main()
