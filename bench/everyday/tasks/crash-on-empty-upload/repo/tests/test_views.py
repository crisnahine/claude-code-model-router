from tests.support import WorldCase


class Views(WorldCase):
    def setUp(self):
        super().setUp()
        self.send("readings", "meter,read_on,value\nP-101,2026-10-31,100\nP-101,2026-11-30,150.5\nW-104,2026-11-28,9\n")
        self.send("tariffs", "kind;valid_from;unit_price;monthly_fee\npower;2026-11-01;0,2931;4,90\n")
        self.send("tenants", "unit,name,moved_in\n1,Orla Finch,2021-05-01\n")

    def get(self, path, who="rhea", **query):
        answer = self.ask("GET", f"/sites{path}", who=who, query=query)
        self.assertEqual(answer.status, 200, answer.payload)
        return answer.payload

    def test_sites(self):
        self.assertEqual([(s["code"], s["closed_on"]) for s in self.get("")["sites"]], [("kiln", "2026-03-31"), ("mill", None)])

    def test_readings_of_a_month(self):
        shown = self.get("/mill/readings")
        self.assertEqual(shown["month"], "2026-11")
        self.assertEqual([(r["meter"], r["unit"], r["value"]) for r in shown["readings"]], [("W-104", "2", "9.000"), ("P-101", "1", "150.500")])
        self.assertEqual(shown["missing"], ["W-102", "P-103", "H-106", "P-105"])
        self.assertEqual(len(self.get("/mill/readings", month="2026-10")["readings"]), 1)

    def test_tenants_and_tariffs(self):
        self.assertEqual(self.get("/mill/tenants")["tenants"], [
            {"unit": "1", "name": "Orla Finch", "email": "", "moved_in": "2021-05-01"}])
        self.assertEqual(self.get("/mill/tariffs")["tariffs"], [
            {"kind": "power", "valid_from": "2026-11-01", "unit_price": "0.2931", "monthly_fee": "4.90"}])

    def test_the_import_log(self):
        self.send("readings", "meter,read_on,value\nP-1,2026-11-30,150.5\n")
        shown = self.get("/mill/imports", limit="2")["imports"]
        self.assertEqual(shown[0], {
            "at": "2026-12-02T07:45:00", "kind": "readings", "login": "cato", "outcome": "refused", "code": "bad_row", "line": 2, "rows": 0})
        self.assertEqual([(e["kind"], e["rows"]) for e in shown], [("readings", 0), ("tenants", 1)])

    def test_bills(self):
        shown = self.get("/mill/bills", who="ada")
        self.assertEqual(shown["bills"], [{"unit": "1", "tenant": "Orla Finch", "total": "19.70", "complete": False}])
        text = self.get("/mill/bills/1", who="ada")
        self.assertIn("50.500 kWh", text)
        self.assertIn("Lines marked as open", text)

    def test_queries_without_sense(self):
        for path, query in (("readings", {"month": "11/2026"}), ("imports", {"limit": "0"}), ("imports", {"limit": "all"})):
            with self.subTest(path, **query):
                self.assertRefused(self.ask("GET", f"/sites/mill/{path}", query=query), 400, "bad_query")
