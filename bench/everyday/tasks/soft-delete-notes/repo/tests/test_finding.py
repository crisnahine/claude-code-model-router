from tests.helpers import FRIDAY, BoxCase


class Search(BoxCase):
    def found(self, query, person="Ottilie"):
        return [note["title"] for note in self.ok("GET", f"/search?q={query}", person=person)]

    def test_all_the_words(self):
        self.note("Frost plan", "Fleece on bench 3")
        self.note("Seed orders", "Hollis is out of fleece")
        self.assertEqual(self.found("Fleece"), ["Seed orders", "Frost plan"])
        self.assertEqual(self.found("fleece+bench"), ["Frost plan"])
        self.assertEqual(self.found("fle*+hol*"), ["Seed orders"])
        self.assertEqual(self.found("flee"), [])

    def test_the_title_comes_first(self):
        self.note("Boiler", "Bleed it")
        self.note("Monday", "Look at the boiler", now=FRIDAY)
        self.assertEqual(self.found("boiler"), ["Boiler", "Monday"])

    def test_only_in_the_notebooks_of_the_person(self):
        self.note("Boiler")
        self.assertEqual(self.found("boiler", "Perpetua"), ["Boiler"])
        self.assertEqual(self.found("boiler", "Lucan"), [])

    def test_a_search_for_nothing(self):
        for query in ("", "the", "*"):
            self.assertEqual(self.call("GET", f"/search?q={query}")[0], 400)


class Tags(BoxCase):
    def test_the_most_used_first(self):
        self.note("One", "#frost #bench-3")
        self.note("Two", "#Frost and more #frost")
        self.assertEqual(self.ok("GET", f"/notebooks/{self.book}/tags"),
                         [{"tag": "frost", "notes": 2}, {"tag": "bench-3", "notes": 1}])

    def test_letters_that_a_tag_begins_with(self):
        self.note("One", "#frost #fruit #bench-3")
        self.assertEqual(self.ok("GET", "/tags?start=FR"), ["frost", "fruit"])
        self.assertEqual(self.ok("GET", "/tags?start=fr", person="Lucan"), [])


class Links(BoxCase):
    def test_both_directions(self):
        boiler = self.note("Boiler", "Oil from [[Hollis]], see [[Pump]]")
        pump = self.note("Pump", "Next to the [[Boiler]]")
        self.assertEqual(self.ok("GET", f"/notes/{boiler}/links"), {
            "to": [{"id": pump, "title": "Pump"}],
            "from": [{"title": "Hollis", "id": None}, {"title": "Pump", "id": pump}]})

    def test_links_that_lead_nowhere(self):
        boiler = self.note("Boiler", "Oil from [[Hollis]]")
        self.assertEqual(self.ok("GET", f"/notebooks/{self.book}/broken-links"),
                         [{"id": boiler, "title": "Boiler", "missing": "Hollis"}])
        self.note("Hollis", "01200 4960114")
        self.assertEqual(self.ok("GET", f"/notebooks/{self.book}/broken-links"), [])


class Routes(BoxCase):
    def test_wrong_ones(self):
        self.assertEqual(self.call("GET", "/boiler")[0], 404)
        self.assertEqual(self.call("POST", "/search?q=x"), (405, {"error": "/search takes GET"}))
