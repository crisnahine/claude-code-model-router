import sqlite3
import tempfile
import unittest
from pathlib import Path

from notebox import db


class Migrations(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"

    def test_the_numbers_have_no_gap(self):
        numbers = [number for number, _ in db.migrations()]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))

    def test_a_new_database_has_had_them_all(self):
        database = db.connect(self.path)
        self.assertEqual(database.execute("PRAGMA user_version").fetchone()[0], db.migrations()[-1][0])
        database.close()

    def test_an_old_database_keeps_its_notes(self):
        old = sqlite3.connect(str(self.path), isolation_level=None)
        old.executescript(db.migrations()[0][1].read_text(encoding="utf-8"))
        old.execute("PRAGMA user_version = 1")
        old.execute("INSERT INTO people VALUES (1, 'Ottilie')")
        old.execute("INSERT INTO notebooks VALUES (1, 'Greenhouse', '2025-02-10T08:00:00Z')")
        old.execute("INSERT INTO notes VALUES (1, 1, 'Boiler', 'Bleed it', 1, ?, ?)", ["2025-02-10T08:00:00Z"] * 2)
        old.close()
        database = db.connect(self.path)
        note = database.execute("SELECT title, pinned FROM notes").fetchone()
        self.assertEqual(tuple(note), ("Boiler", 0))
        database.close()


class Transactions(unittest.TestCase):
    def test_all_or_nothing(self):
        database = db.connect(":memory:")
        with self.assertRaises(ZeroDivisionError):
            with db.transaction(database):
                with db.transaction(database):
                    database.execute("INSERT INTO people (name) VALUES ('Ottilie')")
                1 / 0
        self.assertEqual(database.execute("SELECT count(*) FROM people").fetchone()[0], 0)
        database.close()
