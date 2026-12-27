from tests.support import WorldCase

FILE = """unit,name,email,moved_in
1,Orla  Finch,orla@post.example,2021-05-01
2,"Vance, Milo",,2024-02-15
"""


class TenantsUpload(WorldCase):
    def here(self):
        return {t["unit"]: (t["name"], t["email"], t["moved_in"]) for t in self.store.tenants("mill")}

    def test_the_first_list(self):
        self.assertEqual(self.send("tenants", FILE).payload, {"rows": 2, "new": 2, "left": 0})
        self.assertEqual(self.here(), {
            "1": ("Orla Finch", "orla@post.example", "2021-05-01"), "2": ("Vance, Milo", "", "2024-02-15")})
        self.assertEqual(self.log(), [("tenants", "accepted", None, None, 2)])

    def test_a_tenant_leaves_and_another_comes(self):
        self.send("tenants", FILE)
        self.now = self.now.replace(day=9)
        answer = self.send("tenants", "name,unit,moved_in\nOrla Finch,1,2021-06-01\nJude Marsh,Shop,2026-12-01\n")
        self.assertEqual(answer.payload, {"rows": 2, "new": 1, "left": 1})
        self.assertEqual(self.here(), {"1": ("Orla Finch", "", "2021-06-01"), "Shop": ("Jude Marsh", "", "2026-12-01")})
        before = {t["unit"]: t["name"] for t in self.store.tenants("mill", on="2026-12-08")}
        self.assertEqual(before, {"1": "Orla Finch", "2": "Vance, Milo", "Shop": "Jude Marsh"})

    def test_a_unit_goes_to_another_tenant(self):
        self.send("tenants", FILE)
        answer = self.send("tenants", FILE.replace("Orla  Finch", "Pia Dray"))
        self.assertEqual(answer.payload, {"rows": 2, "new": 1, "left": 1})

    def test_the_same_list_again(self):
        self.send("tenants", FILE)
        self.assertEqual(self.send("tenants", FILE).payload, {"rows": 2, "new": 0, "left": 0})

    def test_blank_lines(self):
        text = "\n,,,\nUnit,Name,Email,Moved_in\n\n1,Orla Finch,,2021-05-01\n , ,,\n\n"
        self.assertEqual(self.send("tenants", text).payload["rows"], 1)

    def test_a_refused_list_changes_nothing(self):
        self.send("tenants", FILE)
        here = self.here()
        for row in ("9,Jude Marsh,,2026-12-01", "1,Jude Marsh,,2026-12-01", "Shop,,,2026-12-01", "Shop,Jude Marsh,jude,2026-12-01",
                    "Shop,Jude Marsh,,1.12.2026", "Shop,Jude Marsh"):
            with self.subTest(row):
                self.assertRefused(self.send("tenants", f"unit,name,email,moved_in\n1,Pia Dray,,2026-12-01\n{row}\n"), 422, "bad_row", 3)
                self.assertEqual(self.here(), here)

    def test_a_column_is_missing(self):
        self.assertRefused(self.send("tenants", "unit,name\n1,Orla Finch\n"), 422, "wrong_header")
