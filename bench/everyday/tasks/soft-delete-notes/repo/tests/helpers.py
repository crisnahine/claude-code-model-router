"""A notebook with three people and a few notes, in a database of its own."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from notebox import api, db, notebooks, people
from notebox.cli import main

MONDAY = "2026-11-02T08:00:00Z"
TUESDAY = "2026-11-03T08:00:00Z"
FRIDAY = "2026-11-06T08:00:00Z"


class BoxCase(unittest.TestCase):
    """Ottilie and Osmund edit the notebook Greenhouse, Perpetua reads it, and Lucan has nothing to do with it."""

    maxDiff = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = db.connect(self.folder / "test.db")
        self.addCleanup(self.db.close)
        for name in ("Ottilie", "Osmund", "Perpetua", "Lucan"):
            people.add(self.db, name)
        self.book = notebooks.create(self.db, "Greenhouse", "Ottilie", MONDAY)
        people.set_role(self.db, self.book, "Osmund", "editor")
        people.set_role(self.db, self.book, "Perpetua", "reader")

    def call(self, method, target, body=None, person="Ottilie", now=TUESDAY):
        return api.handle(self.db, method, target, person, body, now)

    def ok(self, method, target, body=None, person="Ottilie", now=TUESDAY):
        """What a request gives that has to work."""
        status, data = self.call(method, target, body, person, now)
        self.assertIn(status, (200, 201, 204), data)
        return data

    def note(self, title, body="", now=MONDAY, person="Ottilie"):
        """Writes a note and gives its number."""
        return self.ok("POST", f"/notebooks/{self.book}/notes", {"title": title, "body": body}, person, now)["id"]

    def command(self, *argv, now=TUESDAY):
        """Runs a command, and gives its exit code, stdout and stderr."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", str(self.folder / "test.db"), "--now", now, *map(str, argv)])
        return code, out.getvalue(), err.getvalue()
