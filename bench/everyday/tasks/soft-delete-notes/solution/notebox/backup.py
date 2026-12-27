"""A backup is one JSON file with all that can't be worked out from the rest. Words, tags and links of the notes come
from their text, so load() makes them anew. Deleted notes are in it too, with their time in deleted_at."""
import json

from notebox import notes
from notebox.db import transaction
from notebox.errors import Conflict, Invalid

FORMAT = 1
SINCE_THEN = {"deleted_at"}  # columns that older backups don't have, and that may be null
TABLES = {
    "people": ("id", "name"),
    "notebooks": ("id", "name", "created_at"),
    "members": ("notebook_id", "person_id", "role"),
    "notes": ("id", "notebook_id", "title", "body", "author_id", "created_at", "updated_at", "pinned",
              "deleted_at"),
    "reminders": ("id", "note_id", "person_id", "due_at", "sent_at"),
    "activity": ("id", "at", "notebook_id", "person", "verb", "note_id", "title"),
}


def dump(db):
    data = {"format": FORMAT}
    with transaction(db):
        for table, columns in TABLES.items():
            rows = db.execute(f"SELECT {', '.join(columns)} FROM {table} ORDER BY 1, 2")
            data[table] = [dict(row) for row in rows]
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def load(db, text):
    """Puts a backup into a database that has nothing in it yet."""
    try:
        data = json.loads(text)
    except ValueError as error:
        raise Invalid(f"that is no backup: {error}") from None
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise Invalid(f"that is no backup of format {FORMAT}")
    with transaction(db):
        for table in ("people", "notebooks"):
            if db.execute(f"SELECT 1 FROM {table}").fetchone():
                raise Conflict("a backup goes into an empty database only")
        for table, columns in TABLES.items():
            marks = ", ".join("?" * len(columns))
            db.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",
                           [[row.get(column) if column in SINCE_THEN else row[column] for column in columns]
                            for row in data[table]])
        for note in data["notes"]:
            notes._index(db, note["id"], note["title"], note["body"])
    return len(data["notes"])
