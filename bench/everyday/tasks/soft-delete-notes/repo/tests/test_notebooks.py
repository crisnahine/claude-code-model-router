from tests.helpers import FRIDAY, MONDAY, BoxCase


class Notebooks(BoxCase):
    def test_the_list(self):
        self.note("Boiler")
        self.note("Pump", now=FRIDAY)
        self.ok("POST", "/notebooks", {"name": "Accounts"}, "Perpetua")
        self.assertEqual(self.ok("GET", "/notebooks", person="Perpetua"), [
            {"id": 2, "name": "Accounts", "role": "editor", "notes": 0, "changed_at": None},
            {"id": 1, "name": "Greenhouse", "role": "reader", "notes": 2, "changed_at": FRIDAY}])
        self.assertEqual(self.ok("GET", "/notebooks", person="Lucan"), [])

    def test_a_name_is_there_once(self):
        self.assertEqual(self.call("POST", "/notebooks", {"name": "Greenhouse"})[0], 409)

    def test_only_an_empty_one_can_go(self):
        self.note("Boiler")
        self.assertEqual(self.call("DELETE", f"/notebooks/{self.book}")[0], 409)
        self.ok("POST", "/notebooks", {"name": "Shop"})
        self.assertEqual(self.call("DELETE", "/notebooks/2", person="Osmund")[0], 404)
        self.assertEqual(self.call("DELETE", "/notebooks/2")[0], 204)
        self.assertEqual([book["name"] for book in self.ok("GET", "/notebooks")], ["Greenhouse"])


class Activity(BoxCase):
    def test_it_outlives_the_note(self):
        number = self.note("Boiler")
        self.ok("PUT", f"/notes/{number}", {"title": "The boiler"}, "Osmund")
        self.ok("DELETE", f"/notes/{number}", now=FRIDAY)
        lines = self.ok("GET", f"/notebooks/{self.book}/activity", person="Perpetua")
        self.assertEqual([(line["person"], line["verb"], line["title"]) for line in lines],
                         [("Ottilie", "deleted", "The boiler"), ("Osmund", "changed", "The boiler"),
                          ("Ottilie", "created", "Boiler")])
        self.assertEqual((lines[0]["at"], lines[2]["at"], lines[0]["note_id"]), (FRIDAY, MONDAY, number))
