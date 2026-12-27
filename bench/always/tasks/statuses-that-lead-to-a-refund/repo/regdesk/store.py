"""Registrations in the database."""
import sqlite3
from datetime import date
from pathlib import Path
from types import SimpleNamespace

SCHEMA = Path(__file__).resolve().parent.parent / "db" / "schema.sql"


class WrongStatus(Exception):
    """What was asked for doesn't go with the status that the registration has."""


class Store:
    def __init__(self, path, today=None):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.today = today or date.today()

    def add_session(self, session, held_on, places):
        self.db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (session, held_on.isoformat(), places))
        self.db.commit()

    def held_on(self, session):
        return date.fromisoformat(self.db.execute("SELECT held_on FROM sessions WHERE id = ?", (session,)).fetchone()[0])

    def places_left(self, session, taking):
        places = self.db.execute("SELECT places FROM sessions WHERE id = ?", (session,)).fetchone()[0]
        return places - len(self.where(session, *taking))

    def add(self, candidate, session, status, company=None):
        row = self.db.execute("INSERT INTO registrations (candidate, session, status, company, changed_on) VALUES (?, ?, ?, ?, ?)",
                              (candidate, session, status, company, self.today.isoformat()))
        self._note(row.lastrowid, status, "new")
        return self.get(row.lastrowid)

    def get(self, number):
        row = self.db.execute("SELECT * FROM registrations WHERE id = ?", (number,)).fetchone()
        return SimpleNamespace(**dict(row)) if row else None

    def by_reference(self, reference):
        row = self.db.execute("SELECT id FROM registrations WHERE reference = ?", (reference,)).fetchone()
        return self.get(row["id"]) if row else None

    def where(self, session, *statuses):
        marks = ", ".join("?" * len(statuses))
        rows = self.db.execute(f"SELECT id FROM registrations WHERE session = ? AND status IN ({marks}) ORDER BY id", (session, *statuses))
        return [self.get(row["id"]) for row in rows.fetchall()]

    def change(self, registration, **fields):
        """Writes fields of a registration, in the database and in the object."""
        for name, value in fields.items():
            self.db.execute(f"UPDATE registrations SET {name} = ? WHERE id = ?", (value, registration.id))
            setattr(registration, name, value)
        self.db.commit()

    def move(self, registration, status, note):
        """Gives a registration its next status."""
        self.change(registration, status=status, changed_on=self.today.isoformat())
        self._note(registration.id, status, note)

    def _note(self, number, status, note):
        self.db.execute("INSERT INTO history VALUES (?, ?, ?, ?)", (number, status, note, self.today.isoformat()))
        self.db.commit()


def expect(registration, *statuses):
    if registration.status not in statuses:
        raise WrongStatus(f"{registration.id} is {registration.status}")
