import unittest

from kit.errors import Invalid, NotFound, Refused
from services.tenants.service import create
from tests.helpers import Clock, staff, tenant, trail


class TenantsTest(unittest.TestCase):
    def setUp(self):
        self.tenants = create(":memory:", trail(), clock=Clock())
        self.office = staff("manager")
        self.mo = self.tenants.add(self.office, "Mo Tarrant", email="mo@example.org", phone="07700 900 123",
                                   born="1984-05-31", status="active")
        self.ada = self.tenants.add(self.office, "Ada Birch")

    def test_values_are_tidied(self):
        self.assertEqual(self.tenants.get(self.office, self.mo)["phone"], "07700900123")
        with self.assertRaises(Invalid):
            self.tenants.update(self.office, self.mo, email="not an address")

    def test_who_sees_what(self):
        self.assertEqual(self.tenants.get(tenant(self.mo), self.mo)["name"], "Mo Tarrant")
        self.assertEqual(self.tenants.sensitive(tenant(self.mo), self.mo)["born"], "1984-05-31")
        with self.assertRaises(Refused):
            self.tenants.get(tenant(self.mo), self.ada)
        with self.assertRaises(Refused):
            self.tenants.sensitive(staff("agent"), self.mo)

    def test_tenants_change_their_contact_only(self):
        self.tenants.update(tenant(self.mo), self.mo, phone="07700 900 456")
        self.assertEqual(self.tenants.get(self.office, self.mo)["phone"], "07700900456")
        with self.assertRaises(Refused):
            self.tenants.update(tenant(self.mo), self.mo, name="Someone Else")

    def test_merging_fills_the_gaps(self):
        double = self.tenants.add(self.office, "Ada M Birch", email="ada@example.org")
        self.tenants.merge(self.office, self.ada, double)
        self.assertEqual(self.tenants.get(self.office, self.ada)["email"], "ada@example.org")
        self.assertEqual(self.tenants.get(self.office, self.ada)["name"], "Ada Birch")
        with self.assertRaises(NotFound):
            self.tenants.get(self.office, double)

    def test_closing_is_all_or_nothing_for_unknown_ids(self):
        with self.assertRaises(NotFound):
            self.tenants.close(self.office, [self.mo, "T-9"])
        self.assertEqual(self.tenants.get(self.office, self.mo)["status"], "active")

    def test_erasing(self):
        with self.assertRaises(Refused):
            self.tenants.erase(self.office, self.mo)
        self.tenants.close(self.office, [self.mo])
        self.tenants.erase(self.office, self.mo)
        with self.assertRaises(NotFound):
            self.tenants.get(self.office, self.mo)

    def test_an_export(self):
        self.assertEqual(self.tenants.export(self.office, ["id", "status"]),
                         f"id,status\n{self.mo},active\n{self.ada},applicant\n")


if __name__ == "__main__":
    unittest.main()
