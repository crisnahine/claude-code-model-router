import unittest

from gatehouse.errors import PolicyError, Unknown
from tests.helpers import Clock, service


class Roles(unittest.TestCase):
    def test_through_nested_groups(self):
        gate = service()
        self.assertEqual([gate.role(p, "tools") for p in ("ann", "ben", "cleo", "gil")],
                         ["owner", "editor", "editor", "editor"])
        self.assertEqual([gate.role(p, "plans") for p in ("ann", "ben", "cleo", "gil")],
                         ["owner", "reader", "reader", None])

    def test_actions(self):
        gate = service()
        self.assertEqual([gate.may("cleo", a, "plans") for a in ("read", "comment", "write", "share")],
                         [True, True, False, False])
        self.assertTrue(gate.may("cleo", "delete", "tools"))
        with self.assertRaises(PolicyError):
            gate.may("cleo", "paint", "tools")

    def test_closed_folder(self):
        gate = service()
        self.assertEqual(gate.who_may_open("safe"), {"cleo": "reader"})
        gate.close("safe", False)
        self.assertEqual(gate.who_may_open("safe"), {"ann": "owner", "cleo": "reader"})

    def test_unknown(self):
        gate = service()
        for question in (lambda: gate.role("dan", "plans"), lambda: gate.role("ann", "attic"),
                         lambda: gate.people_in("choir"), lambda: gate.groups_of("dan")):
            with self.assertRaises(Unknown):
                question()

    def test_suspended(self):
        gate = service()
        self.assertEqual(gate.role("ben", "tools"), "editor")
        gate.suspend("ben")
        self.assertIsNone(gate.role("ben", "tools"))
        self.assertIn("ben", gate.people_in("crew"))
        gate.reinstate("ben")
        self.assertEqual(gate.role("ben", "tools"), "editor")


class Lists(unittest.TestCase):
    def test_groups_of(self):
        gate = service()
        self.assertEqual(gate.groups_of("cleo"), ["crew", "night", "site"])
        self.assertEqual(gate.groups_of("gil"), ["crew"])

    def test_people_in(self):
        gate = service()
        self.assertEqual(gate.people_in("site"), ["ann", "ben", "cleo"])
        self.assertEqual(gate.people_in("crew"), ["ben", "cleo", "gil"])

    def test_who_may_open_agrees_with_role(self):
        gate = service()
        for folder in ("top", "plans", "tools", "safe"):
            found = {p: gate.role(p, folder) for p in ("ann", "ben", "cleo", "gil")}
            self.assertEqual(gate.who_may_open(folder), {p: r for p, r in found.items() if r})


class Changes(unittest.TestCase):
    def test_leaving(self):
        gate = service()
        self.assertEqual(gate.role("gil", "tools"), "editor")
        gate.leave("gil", "crew")
        self.assertIsNone(gate.role("gil", "tools"))
        with self.assertRaises(Unknown):
            gate.leave("gil", "crew")

    def test_nesting(self):
        gate = service()
        self.assertIsNone(gate.role("cleo", "top"))
        gate.nest("night", "office")
        self.assertEqual(gate.role("cleo", "top"), "owner")
        self.assertEqual(gate.people_in("office"), ["ann", "cleo"])

    def test_grants(self):
        gate = service()
        gate.grant("person:gil", "top", "reader")
        self.assertEqual(gate.role("gil", "plans"), "reader")
        gate.revoke("person:gil", "top")
        self.assertIsNone(gate.role("gil", "plans"))
        with self.assertRaises(Unknown):
            gate.revoke("person:gil", "top")

    def test_an_end(self):
        clock = Clock()
        gate = service(clock)
        gate.join("gil", "office", clock.now + 600)
        self.assertEqual(gate.groups_of("gil"), ["crew", "office"])
        clock.now += 599
        self.assertEqual(gate.groups_of("gil"), ["crew", "office"])
        clock.now += 1
        self.assertEqual(gate.groups_of("gil"), ["crew"])

    def test_audit(self):
        gate = service()
        gate.leave("gil", "crew")
        gate.grant("group:crew", "safe", "reader")
        self.assertEqual([(e.what, e.args) for e in gate.audit.about("crew")],
                         [("leave", ("gil", "crew")), ("grant", ("group:crew", "safe", "reader"))])
        self.assertEqual(len(gate.audit.text().splitlines()), 2)


class Policy(unittest.TestCase):
    def test_no_circles(self):
        gate = service()
        for child, parent in (("site", "night"), ("site", "site"), ("crew", "night")):
            with self.assertRaises(PolicyError):
                gate.nest(child, parent)

    def test_not_too_deep(self):
        gate = service()
        above = "night"
        for n in range(5):
            gate.create_group(f"deep-{n}", "Deep")
            gate.nest(f"deep-{n}", above)
            above = f"deep-{n}"
        gate.create_group("deeper", "Deeper")
        with self.assertRaises(PolicyError):
            gate.nest("deeper", above)

    def test_units_are_for_hr(self):
        gate = service()
        with self.assertRaises(PolicyError):
            gate.create_group("unit-x", "X")
        with self.assertRaises(PolicyError):
            gate.create_group("crew", "Another")
        with self.assertRaises(Unknown):
            gate.unnest("night", "site")


if __name__ == "__main__":
    unittest.main()
