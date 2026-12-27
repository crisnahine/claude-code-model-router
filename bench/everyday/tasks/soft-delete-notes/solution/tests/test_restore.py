import json

from notebox import backup, db
from tests.helpers import FRIDAY, MONDAY, TUESDAY, BoxCase

SUNDAY = "2026-11-08T08:00:00Z"


class Deleted(BoxCase):
    """The boiler links to the pump and the other way round. Then somebody deletes the boiler."""

    def setUp(self):
        super().setUp()
        self.boiler = self.note("Boiler", "Oil, see [[Pump]] and [[Hollis]] #winter #oil")
        self.pump = self.note("Pump", "Next to the [[Boiler]] #winter", now=TUESDAY)
        self.ok("PUT", f"/notes/{self.boiler}/pin")
        self.ok("POST", f"/notes/{self.boiler}/reminders", {"due_at": FRIDAY}, "Perpetua")
        self.before = self.everything()
        self.ok("DELETE", f"/notes/{self.boiler}", now=TUESDAY)

    def everything(self):
        targets = ["/notebooks", "/search?q=oil", "/search?q=pump", "/tags?start=o", "/reminders"]
        targets += [f"/notes/{number}{more}" for number in (self.boiler, self.pump) for more in ("", "/links")]
        targets += [f"/notebooks/{self.book}/{more}" for more in ("notes", "notes?tag=winter", "tags", "broken-links")]
        found = {target: self.ok("GET", target, person="Perpetua") for target in targets}
        found["digest"] = self.command("digest", "Greenhouse", now=FRIDAY)
        return found

    def restore(self, person="Osmund", now=SUNDAY):
        return self.call("POST", f"/notes/{self.boiler}/restore", person=person, now=now)


class Hidden(Deleted):
    def test_the_note_itself(self):
        for method, more, body in (("GET", "", None), ("PUT", "", {"body": "x"}), ("DELETE", "", None),
                                   ("PUT", "/pin", None), ("GET", "/links", None),
                                   ("POST", "/reminders", {"due_at": FRIDAY})):
            with self.subTest(method + more):
                self.assertEqual(self.call(method, f"/notes/{self.boiler}{more}", body)[0], 404)

    def test_lists_and_counts(self):
        self.assertEqual([note["title"] for note in self.ok("GET", f"/notebooks/{self.book}/notes")], ["Pump"])
        self.assertEqual(self.ok("GET", "/notebooks")[0]["notes"], 1)
        self.assertEqual(self.ok("GET", f"/notebooks/{self.book}/tags"), [{"tag": "winter", "notes": 1}])
        self.assertEqual(self.ok("GET", "/tags?start=o"), [])
        self.assertEqual(self.ok("GET", "/search?q=oil"), [])

    def test_links(self):
        self.assertEqual(self.ok("GET", f"/notes/{self.pump}/links"),
                         {"to": [], "from": [{"title": "Boiler", "id": None}]})
        self.assertEqual(self.ok("GET", f"/notebooks/{self.book}/broken-links"),
                         [{"id": self.pump, "title": "Pump", "missing": "Boiler"}])

    def test_what_goes_out(self):
        digest = self.command("digest", "Greenhouse", now=FRIDAY)[1]
        self.assertIn("Greenhouse: 1 notes", digest)
        self.assertNotIn("Boiler (", digest)
        self.command("export", "Greenhouse", self.folder / "out")
        self.assertEqual(sorted(path.name for path in (self.folder / "out").iterdir()), ["0002-pump.md", "index.md"])
        self.assertNotIn("](", (self.folder / "out/0002-pump.md").read_text(encoding="utf-8"))

    def test_an_empty_notebook_goes_with_its_deleted_notes(self):
        self.assertEqual(self.call("DELETE", f"/notebooks/{self.book}")[0], 409)
        self.ok("DELETE", f"/notes/{self.pump}")
        self.assertEqual(self.call("DELETE", f"/notebooks/{self.book}")[0], 204)
        self.assertEqual(self.restore()[0], 404)


class Restored(Deleted):
    def test_all_is_as_it_was(self):
        note = self.restore()
        self.assertEqual(note, (200, self.before[f"/notes/{self.boiler}"]))
        self.assertEqual(self.everything(), self.before)

    def test_who_may(self):
        self.assertEqual(self.restore("Perpetua")[0], 403)
        self.assertEqual(self.restore("Lucan")[0], 404)
        self.assertEqual(self.call("GET", f"/notes/{self.boiler}")[0], 404)

    def test_only_a_deleted_note(self):
        self.assertEqual(self.call("POST", f"/notes/{self.pump}/restore")[0], 404)
        self.assertEqual(self.call("POST", "/notes/99/restore")[0], 404)

    def test_its_title_may_be_taken(self):
        other = self.note("Boiler", "The new one")
        self.assertEqual(self.ok("GET", f"/notes/{self.pump}/links")["from"], [{"title": "Boiler", "id": other}])
        self.assertEqual(self.restore()[0], 409)
        self.assertEqual(self.call("GET", f"/notes/{self.boiler}")[0], 404)
        self.ok("DELETE", f"/notes/{other}")
        self.assertEqual(self.restore()[0], 200)
        self.assertEqual(self.call("POST", f"/notes/{other}/restore")[0], 409)

    def test_a_reminder_waits_for_its_note(self):
        self.assertEqual(self.command("remind", now=FRIDAY), (0, "", ""))
        self.restore()
        self.assertEqual(self.command("remind", now=SUNDAY), (0, f"Perpetua\t{self.boiler}\tBoiler\n", ""))
        self.assertEqual(self.command("remind", now=SUNDAY), (0, "", ""))

    def test_the_activity(self):
        self.restore()
        lines = self.ok("GET", f"/notebooks/{self.book}/activity")
        self.assertEqual(lines[0], {"at": SUNDAY, "person": "Osmund", "verb": "restored", "note_id": self.boiler,
                                    "title": "Boiler"})
        self.assertEqual(lines[1]["verb"], "deleted")

    def test_on_the_command_line(self):
        self.assertEqual(self.command("restore", self.boiler, "--as", "Perpetua")[0], 1)
        self.assertEqual(self.command("restore", self.boiler, "--as", "Osmund"),
                         (0, f"restored note {self.boiler}: Boiler\n", ""))
        self.assertEqual(self.command("restore", self.boiler, "--as", "Osmund")[0], 1)


class Backups(Deleted):
    def load(self, text):
        self.db.close()
        self.db = db.connect(self.folder / "other.db")
        backup.load(self.db, text)

    def test_a_deleted_note_comes_along(self):
        text = backup.dump(self.db)
        self.assertEqual([note["deleted_at"] for note in json.loads(text)["notes"]], [TUESDAY, None])
        self.load(text)
        self.assertEqual(self.call("GET", f"/notes/{self.boiler}")[0], 404)
        self.restore()
        self.assertEqual([note["id"] for note in self.ok("GET", "/search?q=oil")], [self.boiler])

    def test_a_backup_from_before(self):
        data = json.loads(backup.dump(self.db))
        for note in data["notes"]:
            del note["deleted_at"]
        self.load(json.dumps(data))
        self.assertEqual(self.ok("GET", f"/notes/{self.pump}")["created_at"], TUESDAY)
        self.assertEqual(self.ok("GET", f"/notes/{self.boiler}")["created_at"], MONDAY)
