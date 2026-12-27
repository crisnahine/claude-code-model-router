"""Notebooks: a name, its members and its notes."""
from notebox import people
from notebox.db import transaction
from notebox.errors import Conflict, Invalid, NotFound


def create(db, name, owner, now):
    name = " ".join(name.split())
    if not name:
        raise Invalid("a notebook needs a name")
    with transaction(db):
        if db.execute("SELECT 1 FROM notebooks WHERE name = ?", (name,)).fetchone():
            raise Conflict(f"there is a notebook {name!r} already")
        notebook_id = db.execute("INSERT INTO notebooks (name, created_at) VALUES (?, ?)", (name, now)).lastrowid
        people.set_role(db, notebook_id, owner, "editor")
    return notebook_id


def find(db, name):
    """The id of a notebook, for the command line."""
    row = db.execute("SELECT id FROM notebooks WHERE name = ?", (name,)).fetchone()
    if row is None:
        raise NotFound(f"there is no notebook {name!r}")
    return row["id"]


def of_person(db, person):
    """The notebooks that someone is a member of, with the number of notes and the time of the last change."""
    rows = db.execute("SELECT notebooks.id, notebooks.name, members.role, count(notes.id) AS notes, "
                      "max(notes.updated_at) AS changed_at "
                      "FROM notebooks JOIN members ON members.notebook_id = notebooks.id "
                      "JOIN people ON people.id = members.person_id "
                      "LEFT JOIN notes ON notes.notebook_id = notebooks.id AND notes.deleted_at IS NULL "
                      "WHERE people.name = ? GROUP BY notebooks.id ORDER BY notebooks.name", (person,))
    return [dict(row) for row in rows]


def delete(db, notebook_id):
    """Only an empty notebook can go. Its members, its activity and its deleted notes go with it."""
    with transaction(db):
        if db.execute("SELECT 1 FROM notes WHERE notebook_id = ? AND deleted_at IS NULL", (notebook_id,)).fetchone():
            raise Conflict("the notebook still has notes")
        db.execute("DELETE FROM notes WHERE notebook_id = ?", (notebook_id,))
        db.execute("DELETE FROM notebooks WHERE id = ?", (notebook_id,))
