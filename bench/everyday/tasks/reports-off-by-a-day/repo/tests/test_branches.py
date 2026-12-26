from datetime import date, time

from daybook import branches
from daybook.errors import BadData, DaybookError

from .helpers import BRANCHES, DataCase


class Branches(DataCase):
    def test_loads_all_in_the_order_of_the_file(self):
        self.assertEqual(list(branches.load(self.data)), ["leipzig", "phoenix", "brooklyn"])

    def test_the_start_time_that_holds(self):
        brooklyn = branches.get(self.data, "brooklyn")
        self.assertEqual(brooklyn.start_time(date(2026, 2, 1)), time(0))
        self.assertEqual(brooklyn.start_time(date(2026, 2, 2)), time(2, 30))
        self.assertEqual(brooklyn.start_time(date(2026, 7, 1)), time(2, 30))

    def test_tills_are_on_the_time_of_the_branch_unless_told(self):
        self.assertEqual(branches.get(self.data, "leipzig").till_zone.key, "Europe/Berlin")
        self.write_json("branches.json", [{**BRANCHES[0], "till_zone": "Europe/Lisbon"}])
        self.assertEqual(branches.get(self.data, "leipzig").till_zone.key, "Europe/Lisbon")

    def test_unknown_branch(self):
        with self.assertRaisesRegex(DaybookError, "no branch 'leipzg'; there are leipzig, phoenix, brooklyn"):
            branches.get(self.data, "leipzg")

    def test_what_does_not_fit(self):
        for change in ({"zone": "Europe/Leipzig"}, {"opened": "2023-09-16"}, {"day_starts": []},
                       {"day_starts": [{"from": "2023-09-15", "at": "25:00"}]}):
            with self.subTest(change):
                self.write_json("branches.json", [{**BRANCHES[0], **change}])
                with self.assertRaises(BadData):
                    branches.load(self.data)
