from tests.helpers import ShedCase


class Items(ShedCase):
    def numbers(self, *argv):
        return [line.split()[0] for line in self.output(*argv).splitlines()[2:-2]]

    def test_all_of_them(self):
        self.assertEqual(self.numbers("items"), ["T001", "T002", "T003", "T004", "T005"])

    def test_by_category(self):
        self.assertEqual(self.numbers("items", "--category", "saws, Drills"), ["T001", "T004", "T005"])
        code, out, err = self.shedbook("items", "--category", "drills,pans")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("there is no 'pans', only cleaning, drills, ladders, saws", err)

    def test_what_can_be_lent_now(self):
        self.assertEqual(self.numbers("items", "--free"), ["T002"])


class Members(ShedCase):
    def test_names_stay_in_the_shed(self):
        self.assertNotIn("Pennock", self.output("members"))
        self.assertIn("Pennock", self.output("members", "--private"))

    def test_by_kind(self):
        self.assertEqual(self.output("members", "--kind", "group"), """\
No.   Kind   Joined      Has now  Lent  Fees
----  -----  ----------  -------  ----  ----
M003  group  2022-04-23        1     2  5.00

1 members
""")


class Late(ShedCase):
    def test_the_latest_first(self):
        self.assertEqual(self.numbers(), ["L0004", "L0005"])

    def test_by_kind(self):
        self.assertEqual(self.numbers("--kind", "standard"), ["L0005"])
        self.assertEqual(self.numbers("--kind", "concession"), [])

    def numbers(self, *argv):
        return [line.split()[0] for line in self.output("late", *argv).splitlines()[2:-2]]
