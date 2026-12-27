from tests.support import WorldCase

FILE = """# Gridmoor Energy, sheet 4 of 2026
kind;valid_from;unit_price;monthly_fee
Power;2026-11-01;0,2931;4,90
heat;2026-11-01;0,1187;7,4
"""


class TariffsUpload(WorldCase):
    def prices(self):
        return [(t["kind"], t["valid_from"], t["unit_price"], t["monthly_fee"]) for t in self.store.tariffs("mill")]

    def test_a_sheet(self):
        self.assertEqual(self.send("tariffs", FILE).payload, {"rows": 2, "valid_from": "2026-11-01"})
        self.assertEqual(self.prices(), [("heat", "2026-11-01", 1187, 740), ("power", "2026-11-01", 2931, 490)])
        self.assertEqual(self.log(), [("tariffs", "accepted", None, None, 2)])

    def test_a_later_sheet_is_added_and_the_same_one_replaced(self):
        self.send("tariffs", FILE)
        self.send("tariffs", "kind;valid_from;unit_price;monthly_fee\npower;2027-01-01;0,3;5\n")
        self.send("tariffs", FILE.replace("0,2931", "0,2913"))
        self.assertEqual([p[:3] for p in self.prices()], [
            ("power", "2027-01-01", 3000), ("heat", "2026-11-01", 1187), ("power", "2026-11-01", 2913)])

    def test_blank_lines_and_remarks(self):
        text = ";;;\r\n# one\r\nkind;monthly_fee;valid_from;unit_price;remark\r\n\r\n#two;;;\r\nwater;3,15;2026-01-01;2,064;fresh\r\n;;;;\r\n"
        self.assertEqual(self.send("tariffs", text).payload["rows"], 1)
        self.assertEqual(self.prices(), [("water", "2026-01-01", 20640, 315)])

    def test_rows_that_can_not_be_right(self):
        for row in ("gas;2026-11-01;0,1;1", ";2026-11-01;0,1;1", "power;2026-11-01;0,1;1", "heat;1.11.2026;0,1;1", "heat;2026-11-02;0,1;1",
                    "heat;2026-11-01;0.1;1", "heat;2026-11-01;0,12345;1", "heat;2026-11-01;0,1", "heat"):
            with self.subTest(row):
                text = f"kind;valid_from;unit_price;monthly_fee\npower;2026-11-01;0,2931;4,90\n{row}\n"
                self.assertRefused(self.send("tariffs", text), 422, "bad_row", 3)
        self.assertEqual(self.prices(), [])

    def test_commas_are_no_separators(self):
        self.assertRefused(self.send("tariffs", "kind,valid_from,unit_price,monthly_fee\npower,2026-11-01,0.3,5\n"), 422, "wrong_header")
