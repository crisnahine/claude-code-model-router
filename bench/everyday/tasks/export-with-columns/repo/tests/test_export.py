import json

from tests.helpers import ShedCase


class Export(ShedCase):
    def test_items_as_csv(self):
        self.assertEqual(self.output("export", "items"), """\
id,name,category,shelf,condition,value,deposit,bought,out,times_lent,note
T001,Cordless drill,drills,A1,good,85.00,20.00,2020-03-14,yes,2,"Two batteries, one charger"
T002,Step ladder,ladders,C1,good,48.00,0.00,2019-06-01,no,1,
T003,Carpet cleaner,cleaning,E1,worn,230.00,50.00,2021-10-09,yes,2,Hoover the carpet before you use it
T004,Tenon saw,saws,B3,broken,18.00,0.00,2019-06-01,no,0,
T005,Hammer drill,drills,A1,new,110.00,1.00,2026-01-10,yes,1,
""")

    def test_loans_as_csv(self):
        self.assertEqual(self.output("export", "loans", "--private"), """\
id,item,item_name,member,member_name,lent,due,back,days_late,fee
L0001,T001,Cordless drill,M001,Hester Mossop,2026-03-04,2026-03-11,2026-03-11,0,0.00
L0002,T003,Carpet cleaner,M002,Wilf Pennock,2026-03-07,2026-03-14,2026-03-21,7,0.70
L0003,T002,Step ladder,M003,Tarnbrook Allotments,2026-03-14,2026-03-21,2026-03-25,4,0.00
L0004,T001,Cordless drill,M003,Tarnbrook Allotments,2026-04-01,2026-04-08,,10,5.00
L0005,T005,Hammer drill,M001,Hester Mossop,2026-04-04,2026-04-11,,7,1.00
L0006,T003,Carpet cleaner,M002,Wilf Pennock,2026-04-11,2026-04-22,,0,0.00
""")

    def test_members_as_json(self):
        data = json.loads(self.output("export", "members", "--format", "json"))
        self.assertEqual((data["table"], data["count"]), ("members", 3))
        self.assertEqual(data["rows"][1], {"id": "M002", "kind": "concession", "joined": "2020-02-08", "loans_open": 1,
                                           "times_lent": 2, "fees": "0.70"})

    def test_an_open_loan_as_json(self):
        data = json.loads(self.output("export", "loans", "--format", "json"))
        self.assertEqual(data["rows"][3], {
            "id": "L0004", "item": "T001", "item_name": "Cordless drill", "member": "M003", "lent": "2026-04-01",
            "due": "2026-04-08", "back": None, "days_late": 10, "fee": "5.00"})

    def test_items_as_text(self):
        lines = self.output("export", "items", "--format", "text").splitlines()
        self.assertEqual(lines[0], "No.   Item            Category  Shelf  Condition   Value  Deposit  Since       Out"
                                   "  Lent  Note")
        self.assertEqual(lines[4], "T003  Carpet cleaner  cleaning  E1     worn       230.00    50.00  2021-10-09  yes"
                                   "     2  Hoover the carpet before yo...")
        self.assertEqual(lines[-1], "5 items")

    def test_nobody_is_named_without_private(self):
        for table in ("items", "members", "loans"):
            for form in ("csv", "json", "text"):
                with self.subTest(table=table, form=form):
                    self.assertNotIn("Mossop", self.output("export", table, "--format", form))
                    self.assertIn("Mossop", self.output("export", table, "--format", form, "--private"))


class Since(ShedCase):
    def test_the_day_itself_counts(self):
        out = self.output("export", "loans", "--since", "2026-04-01")
        self.assertEqual([line[:5] for line in out.splitlines()[1:]], ["L0004", "L0005", "L0006"])

    def test_only_loans_have_a_day(self):
        code, out, err = self.shedbook("export", "items", "--since", "2026-04-01")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("--since: items have no day of a loan", err)


class Files(ShedCase):
    def test_the_same_in_a_file(self):
        code, out, err = self.shedbook("export", "loans", "--out", self.path("loans-out.csv"))
        self.assertEqual((code, out), (0, ""))
        self.assertIn("6 loans written to ", err)
        self.assertEqual(self.text("loans-out.csv"), self.output("export", "loans"))

    def test_a_wrong_date_leaves_the_file_alone(self):
        self.put("old.csv", "of last week\n")
        self.assertEqual(self.shedbook("export", "loans", "--since", "May", "--out", self.path("old.csv"))[0], 2)
        self.assertEqual(self.text("old.csv"), "of last week\n")
