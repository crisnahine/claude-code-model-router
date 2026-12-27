import json

from notebox import backup, db
from tests.helpers import FRIDAY, MONDAY, TUESDAY, BoxCase


class Digest(BoxCase):
    def test_a_week(self):
        self.note("Heating", now="2026-10-20T08:00:00Z")
        old = self.note("Pump", now="2026-10-20T09:00:00Z")
        self.note("Boiler", "Oil from [[Hollis]]", person="Osmund")
        self.ok("PUT", f"/notes/{old}", {"body": "Leaks"})
        self.assertEqual(self.command("digest", "Greenhouse", now=FRIDAY), (0, """\
Greenhouse: 3 notes

New this week:
  Boiler (Osmund, note 3)

Changed this week:
  Pump (note 2)

Links that lead nowhere:
  Boiler -> Hollis
""", ""))


class Export(BoxCase):
    def test_a_folder_of_markdown(self):
        self.note("Boiler & pump", "Oil from [[Hollis]], valve as in [[Heating]]")
        self.note("Heating", "Off in May")
        folder = self.folder / "out"
        self.assertEqual(self.command("export", "Greenhouse", folder)[0], 0)
        self.assertEqual({path.name: path.read_text(encoding="utf-8") for path in folder.iterdir()}, {
            "0001-boiler-pump.md": "# Boiler & pump\n\nOil from Hollis, valve as in [Heating](0002-heating.md)\n\n"
                                   "Last changed 2026-11-02\n",
            "0002-heating.md": "# Heating\n\nOff in May\n\nLast changed 2026-11-02\n",
            "index.md": "# Greenhouse\n\n- [Boiler & pump](0001-boiler-pump.md)\n- [Heating](0002-heating.md)\n"})


class Backup(BoxCase):
    def setUp(self):
        super().setUp()
        self.boiler = self.note("Boiler", "Oil from [[Hollis]] #winter")
        self.ok("POST", f"/notes/{self.boiler}/reminders", {"due_at": FRIDAY})
        self.ok("PUT", f"/notes/{self.boiler}/pin")

    def test_there_and_back(self):
        before = [self.ok("GET", target) for target in (f"/notes/{self.boiler}", f"/notebooks/{self.book}/activity",
                                                        "/search?q=oil", "/reminders", f"/notes/{self.boiler}/links")]
        self.assertEqual(self.command("backup", self.folder / "b.json")[0], 0)
        self.db.close()
        self.db = db.connect(self.folder / "other.db")
        self.assertEqual(backup.load(self.db, (self.folder / "b.json").read_text(encoding="utf-8")), 1)
        after = [self.ok("GET", target) for target in (f"/notes/{self.boiler}", f"/notebooks/{self.book}/activity",
                                                       "/search?q=oil", "/reminders", f"/notes/{self.boiler}/links")]
        self.assertEqual(after, before)

    def test_what_is_in_it(self):
        note = json.loads(backup.dump(self.db))["notes"][0]
        self.assertEqual((note["title"], note["created_at"], note["pinned"]), ("Boiler", MONDAY, 1))

    def test_only_into_an_empty_database(self):
        self.command("backup", self.folder / "b.json")
        code, _, err = self.command("load", self.folder / "b.json")
        self.assertEqual((code, err), (1, "notebox: a backup goes into an empty database only\n"))
        (self.folder / "c.json").write_text('{"notes": []}', encoding="utf-8")
        self.assertEqual(self.command("load", self.folder / "c.json")[0], 1)


class Commands(BoxCase):
    def test_deleting(self):
        number = self.note("Boiler")
        self.assertEqual(self.command("delete", number, "--as", "Perpetua"),
                         (1, "", "notebox: Perpetua may only read this notebook\n"))
        self.assertEqual(self.command("delete", number, "--as", "Osmund", now=TUESDAY),
                         (0, f"deleted note {number}: Boiler\n", ""))
        self.assertEqual(self.command("delete", number, "--as", "Osmund")[0], 1)

    def test_people(self):
        self.assertEqual(self.command("add-person", "Isaura"), (0, "person 5: Isaura\n", ""))
        self.assertEqual(self.command("add-member", "Greenhouse", "Isaura", "reader")[0], 0)
        self.assertEqual(self.ok("GET", "/notebooks", person="Isaura")[0]["role"], "reader")
        self.assertEqual(self.command("add-member", "Orchard", "Isaura", "reader")[0], 1)
