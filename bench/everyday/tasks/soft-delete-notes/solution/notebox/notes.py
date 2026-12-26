"""Notes: read, write, delete, restore. Who may do it is checked in api.py and cli.py, before they come here."""
from notebox import activity, text
from notebox.db import transaction
from notebox.errors import Conflict, Invalid, NotFound

LONGEST_TITLE = 120


def find(db, note_id):
    """The row of a note."""
    row = db.execute("SELECT * FROM notes WHERE id = ? AND deleted_at IS NULL", (note_id,)).fetchone()
    if row is None:
        raise NotFound(f"there is no note {note_id}")
    return row


def find_deleted(db, note_id):
    """The row of a deleted note, for those who want it back. For all others it isn't there."""
    row = db.execute("SELECT * FROM notes WHERE id = ? AND deleted_at IS NOT NULL", (note_id,)).fetchone()
    if row is None:
        raise NotFound(f"there is no note {note_id}")
    return row


def get(db, note_id):
    """A note as the API shows it, with its tags and reminders."""
    note = find(db, note_id)
    author = db.execute("SELECT name FROM people WHERE id = ?", (note["author_id"],)).fetchone()["name"]
    tags = [row["tag"] for row in db.execute("SELECT tag FROM note_tags WHERE note_id = ? ORDER BY tag", (note_id,))]
    reminders = db.execute("SELECT name AS person, due_at, sent_at FROM reminders JOIN people ON people.id = person_id "
                           "WHERE note_id = ? ORDER BY due_at, reminders.id", (note_id,))
    return {"id": note["id"], "notebook_id": note["notebook_id"], "title": note["title"], "body": note["body"],
            "author": author, "pinned": bool(note["pinned"]), "tags": tags,
            "reminders": [dict(row) for row in reminders],
            "created_at": note["created_at"], "updated_at": note["updated_at"]}


def in_notebook(db, notebook_id, tag=None):
    """The notes of a notebook for its list: pinned ones first, then the one that changed last."""
    sql = "SELECT id, title, body, pinned, updated_at FROM notes WHERE notebook_id = ? AND deleted_at IS NULL"
    values = [notebook_id]
    if tag is not None:
        sql += " AND id IN (SELECT note_id FROM note_tags WHERE tag = ?)"
        values.append(tag.casefold())
    rows = db.execute(sql + " ORDER BY pinned DESC, updated_at DESC, id DESC", values)
    return [{"id": row["id"], "title": row["title"], "starts": text.first_line(row["body"]),
             "pinned": bool(row["pinned"]), "updated_at": row["updated_at"]} for row in rows]


def create(db, notebook_id, person_id, person, title, body, now):
    title = _title(title)
    with transaction(db):
        _title_is_free(db, notebook_id, title)
        note_id = db.execute("INSERT INTO notes (notebook_id, title, body, author_id, created_at, updated_at) "
                             "VALUES (?, ?, ?, ?, ?, ?)", (notebook_id, title, body, person_id, now, now)).lastrowid
        _index(db, note_id, title, body)
        activity.record(db, now, person, "created", find(db, note_id))
    return get(db, note_id)


def update(db, note_id, person, now, title=None, body=None):
    with transaction(db):
        note = find(db, note_id)
        title = note["title"] if title is None else _title(title)
        body = note["body"] if body is None else body
        if (title, body) != (note["title"], note["body"]):
            _title_is_free(db, note["notebook_id"], title, note_id)
            db.execute("UPDATE notes SET title = ?, body = ?, updated_at = ? WHERE id = ?", (title, body, now, note_id))
            _index(db, note_id, title, body)
            activity.record(db, now, person, "changed", find(db, note_id))
    return get(db, note_id)


def pin(db, note_id, pinned):
    """A pin is no change of the note: updated_at and the activity stay as they are."""
    find(db, note_id)
    db.execute("UPDATE notes SET pinned = ? WHERE id = ?", (int(pinned), note_id))
    return get(db, note_id)


def delete(db, note_id, person, now):
    with transaction(db):
        note = find(db, note_id)
        activity.record(db, now, person, "deleted", note)
        db.execute("UPDATE notes SET deleted_at = ? WHERE id = ?", (now, note_id))


def restore(db, note_id, person, now):
    """Brings a deleted note back as it was, unless another one has its title by now."""
    with transaction(db):
        note = find_deleted(db, note_id)
        _title_is_free(db, note["notebook_id"], note["title"])
        db.execute("UPDATE notes SET deleted_at = NULL WHERE id = ?", (note_id,))
        activity.record(db, now, person, "restored", note)
    return get(db, note_id)


def _title(title):
    title = " ".join(title.split())
    if not title:
        raise Invalid("a note needs a title")
    if len(title) > LONGEST_TITLE:
        raise Invalid(f"a title has at most {LONGEST_TITLE} characters")
    if "[" in title or "]" in title:
        raise Invalid("a title can't have square brackets, since links are written in them")
    return title


def _title_is_free(db, notebook_id, title, but=None):
    row = db.execute("SELECT id FROM notes WHERE notebook_id = ? AND title = ? AND deleted_at IS NULL",
                     (notebook_id, title)).fetchone()
    if row is not None and row["id"] != but:
        raise Conflict(f"note {row['id']} has the title {title!r} already")


def _index(db, note_id, title, body):
    """Works out again what search, tags and links know about a note."""
    for table in ("note_words", "note_tags", "note_links"):
        db.execute(f"DELETE FROM {table} WHERE note_id = ?", (note_id,))
    db.executemany("INSERT INTO note_words (word, note_id) VALUES (?, ?)",
                   [(word, note_id) for word in sorted(text.words(title, body))])
    db.executemany("INSERT INTO note_tags (note_id, tag) VALUES (?, ?)",
                   [(note_id, tag) for tag in sorted(text.tags(body))])
    db.executemany("INSERT INTO note_links (note_id, title) VALUES (?, ?)",
                   [(note_id, title) for title in sorted(text.links(body))])
