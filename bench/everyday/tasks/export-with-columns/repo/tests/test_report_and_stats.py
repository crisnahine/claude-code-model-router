from tests.helpers import ShedCase


class Report(ShedCase):
    def test_the_sheet(self):
        self.assertEqual(self.output("report", today="2026-04-20"), """\
Tarnbrook Tool Library, week of 2026-04-20

Due this week

No.    Item no.  Item            Member  Lent        Due         Back  Days late   Fee
-----  --------  --------------  ------  ----------  ----------  ----  ---------  ----
L0006  T003      Carpet cleaner  M002    2026-04-11  2026-04-22                0  0.00

1 loans

Late

No.    Item no.  Item            Member  Lent        Due         Back  Days late   Fee
-----  --------  --------------  ------  ----------  ----------  ----  ---------  ----
L0004  T001      Cordless drill  M003    2026-04-01  2026-04-08               12  6.00
L0005  T005      Hammer drill    M001    2026-04-04  2026-04-11                9  1.00

2 loans
""")

    def test_names_for_the_sheet_in_the_shed(self):
        self.assertIn("Tarnbrook Allotments", self.output("report", "--private"))


class Stats(ShedCase):
    def test_a_year(self):
        lines = self.output("stats", "--top", "2").splitlines()
        self.assertEqual(lines[0], "2026: 6 loans to 3 members, 6.70 in fees")
        self.assertEqual(lines[2:5], ["drills          3", "cleaning        2", "ladders         1"])
        self.assertEqual(lines[-2:], ["  2  T001  Cordless drill", "  2  T003  Carpet cleaner"])

    def test_a_year_without_loans(self):
        self.assertTrue(self.output("stats", "--year", "2024").startswith("2024: 0 loans to 0 members"))
        self.assertEqual(self.shedbook("stats", "--year", "2031")[0], 2)
