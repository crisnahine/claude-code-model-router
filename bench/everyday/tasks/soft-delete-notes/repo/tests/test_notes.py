from tests.helpers import FRIDAY, MONDAY, TUESDAY, BoxCase


class Notes(BoxCase):
    def test_a_new_note(self):
        note = self.ok("POST", f"/notebooks/{self.book}/notes",
                       {"title": " Frost  plan", "body": "Fleece on #bench-3 below 2 degrees. #Frost"})
        self.assertEqual(note, {
            "id": 1, "notebook_id": self.book, "title": "Frost plan",
            "body": "Fleece on #bench-3 below 2 degrees. #Frost", "author": "Ottilie", "pinned": False,
            "tags": ["bench-3", "frost"], "reminders": [], "created_at": TUESDAY, "updated_at": TUESDAY})
        self.assertEqual(self.ok("GET", "/notes/1", person="Perpetua"), note)

    def test_a_change(self):
        number = self.note("Boiler", "Bleed it in #october")
        note = self.ok("PUT", f"/notes/{number}", {"body": "Bleed it in #november"}, "Osmund")
        self.assertEqual((note["title"], note["tags"], note["updated_at"]), ("Boiler", ["november"], TUESDAY))

    def test_nothing_changed(self):
        number = self.note("Boiler", "Bleed it")
        self.assertEqual(self.ok("PUT", f"/notes/{number}", {"title": "Boiler"}, now=FRIDAY)["updated_at"], MONDAY)

    def test_a_title_is_there_once(self):
        self.note("Boiler")
        other = self.note("Pump")
        self.assertEqual(self.call("POST", f"/notebooks/{self.book}/notes", {"title": "Boiler", "body": ""})[0], 409)
        self.assertEqual(self.call("PUT", f"/notes/{other}", {"title": "Boiler"})[0], 409)

    def test_titles_that_are_none(self):
        for title in ("", "  ", "a [link]", "x" * 121, None):
            with self.subTest(title):
                status, _ = self.call("POST", f"/notebooks/{self.book}/notes", {"title": title, "body": ""})
                self.assertEqual(status, 400)

    def test_deleting(self):
        number = self.note("Boiler")
        self.assertEqual(self.call("DELETE", f"/notes/{number}"), (204, None))
        self.assertEqual(self.call("GET", f"/notes/{number}")[0], 404)
        self.assertEqual(self.call("DELETE", f"/notes/{number}")[0], 404)

    def test_who_may_do_what(self):
        number = self.note("Boiler")
        for method, body in (("PUT", {"body": "x"}), ("DELETE", None)):
            self.assertEqual(self.call(method, f"/notes/{number}", body, "Perpetua")[0], 403)
            self.assertEqual(self.call(method, f"/notes/{number}", body, "Lucan")[0], 404)
        self.assertEqual(self.call("GET", f"/notes/{number}", person="Lucan"),
                         (404, {"error": f"there is no note {number}"}))


class TheList(BoxCase):
    def test_pinned_ones_then_the_last_change(self):
        first, second = self.note("One"), self.note("Two", now=TUESDAY)
        third = self.note("Three", "\nstarts here", FRIDAY)
        self.ok("PUT", f"/notes/{first}/pin")
        listed = self.ok("GET", f"/notebooks/{self.book}/notes")
        self.assertEqual([note["id"] for note in listed], [first, third, second])
        self.assertEqual(listed[1], {"id": third, "title": "Three", "starts": "starts here", "pinned": False,
                                     "updated_at": FRIDAY})
        self.ok("DELETE", f"/notes/{first}/pin")
        listed = self.ok("GET", f"/notebooks/{self.book}/notes")
        self.assertEqual([note["id"] for note in listed], [third, second, first])

    def test_by_tag(self):
        self.note("One", "#frost")
        number = self.note("Two", "#Slugs")
        self.assertEqual([note["id"] for note in self.ok("GET", f"/notebooks/{self.book}/notes?tag=slugs")], [number])
