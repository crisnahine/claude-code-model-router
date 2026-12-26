from tests.helpers import ShedCase


class Lend(ShedCase):
    def test_a_loan(self):
        self.assertEqual(self.output("lend", "t002", "M001"), "L0007: T002 (Step ladder) to M001, back by 2026-04-25\n")
        self.assertTrue(self.text("loans.csv").endswith("L0007,T002,M001,2026-04-18,2026-04-25,\n"))

    def test_a_deposit(self):
        self.shedbook("back", "T003")
        self.assertIn("Take a deposit of 50.00\n", self.output("lend", "T003", "M001"))

    def test_what_cannot_be_lent(self):
        for item, why in (("T001", "T001 (Cordless drill) is out"), ("T004", "T004 (Tenon saw) is broken"),
                          ("T099", "there is no item T099")):
            with self.subTest(item):
                self.assertEqual(self.shedbook("lend", item, "M001"), (1, "", f"shedbook lend: {why}\n"))

    def test_the_length_of_a_loan(self):
        self.assertIn("back by 2026-05-02", self.output("lend", "T002", "M001", "--days", "14"))
        code, _, err = self.shedbook("lend", "T002", "M001", "--days", "29")
        self.assertEqual((code, err), (2, "shedbook lend: --days: '29' is no whole number from 1 to 28\n"))

    def test_the_most_that_a_member_can_have(self):
        rows = "".join(f"T1{n:02d},Folding chair,events,J1,good,12.00,0.00,2024-05-04,,\n" for n in range(5))
        self.put("items.csv", self.text("items.csv") + rows)
        for n in range(3):
            self.output("lend", f"T1{n:02d}", "M001")
        self.assertIn("M001 has 4 items already", self.shedbook("lend", "T103", "M001")[2])


class Back(ShedCase):
    def test_in_time(self):
        self.assertEqual(self.output("back", "T003"), "T003 (Carpet cleaner) is back, shelf E1\n"
                         "It is marked as worn: look it over before it goes on the shelf\n")
        self.assertIn("L0006,T003,M002,2026-04-11,2026-04-22,2026-04-18\n", self.text("loans.csv"))

    def test_late(self):
        self.assertIn("10 days late: ask for 5.00\n", self.output("back", "T001"))

    def test_late_but_forgiven(self):
        self.assertNotIn("ask for", self.output("back", "T001", "--waive"))

    def test_an_item_that_is_in(self):
        self.assertEqual(self.shedbook("back", "T002"), (1, "", "shedbook back: T002 (Step ladder) isn't out\n"))
