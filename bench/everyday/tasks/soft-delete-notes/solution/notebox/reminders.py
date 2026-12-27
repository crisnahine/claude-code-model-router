"""Reminders: a note comes back to somebody at a time. `python3 -m notebox remind` runs every ten minutes."""
from notebox import times
from notebox.db import transaction


def add(db, note_id, person_id, due_at):
    times.check(due_at, "due_at")
    db.execute("INSERT INTO reminders (note_id, person_id, due_at) VALUES (?, ?, ?)", (note_id, person_id, due_at))


def waiting(db, person):
    """What somebody will be reminded of, the next one first."""
    rows = db.execute("SELECT note_id, title, due_at FROM reminders JOIN notes ON notes.id = note_id "
                      "JOIN people ON people.id = person_id WHERE people.name = ? AND sent_at IS NULL "
                      "AND deleted_at IS NULL "
                      "ORDER BY due_at, reminders.id", (person,))
    return [dict(row) for row in rows]


def send(db, now):
    """The reminders that are due, as (person, note id, title). Each is given once, so it is marked as sent here.
    Those of deleted notes stay as they are, for when the note comes back."""
    with transaction(db):
        due = db.execute("SELECT reminders.id, name, note_id, title FROM reminders JOIN notes ON notes.id = note_id "
                         "JOIN people ON people.id = person_id WHERE sent_at IS NULL AND due_at <= ? "
                         "AND deleted_at IS NULL ORDER BY due_at, reminders.id", (now,)).fetchall()
        db.executemany("UPDATE reminders SET sent_at = ? WHERE id = ?", [(now, row["id"]) for row in due])
    return [(row["name"], row["note_id"], row["title"]) for row in due]
