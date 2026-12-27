import json

from tests.helpers import ShedCase


class ExportColumns(ShedCase):
    def test_the_order_is_the_one_that_was_given(self):
        self.assertEqual(self.output("export", "loans", "--columns", "fee, Item_Name,id", "--since", "2026-04-04"), """\
fee,item_name,id
1.00,Hammer drill,L0005
0.00,Carpet cleaner,L0006
""")

    def test_json(self):
        data = json.loads(self.output("export", "members", "--columns", "fees,id", "--format", "json"))
        self.assertEqual([list(row.items()) for row in data["rows"]][1], [("fees", "0.70"), ("id", "M002")])
        self.assertEqual((data["table"], data["count"]), ("members", 3))

    def test_text(self):
        out = self.output("export", "items", "--columns", "value,name", "--format", "text")
        self.assertEqual(out.splitlines()[:3], [" Value  Item", "------  --------------", " 85.00  Cordless drill"])

    def test_private_columns_take_private(self):
        code, out, err = self.shedbook("export", "items", "--columns", "name,donor")
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "shedbook export: --columns: 'donor' is private, it takes --private\n")
        out = self.output("export", "items", "--columns", "id,donor", "--private")
        self.assertEqual(out.splitlines()[2], "T002,Hester Mossop")

    def test_private_adds_no_column(self):
        self.assertEqual(self.output("export", "members", "--columns", "id", "--private"), "id\nM001\nM002\nM003\n")

    def test_mistakes_leave_the_file_alone(self):
        self.put("old.csv", "of last week\n")
        for text in ("colour", "id,id", "id,", "", "member"):
            with self.subTest(text):
                code, out, err = self.shedbook("export", "items", "--columns", text, "--out", self.path("old.csv"))
                self.assertEqual((code, out), (2, ""))
                self.assertIn("--columns: ", err)
                self.assertEqual(self.text("old.csv"), "of last week\n")
