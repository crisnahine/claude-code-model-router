"""Links between the notes of a notebook. They go by title, so renaming a note breaks the links to it."""


def to_note(db, note):
    """The notes that link to a note, by title."""
    rows = db.execute("SELECT id, title FROM notes WHERE notebook_id = ? AND deleted_at IS NULL AND id IN "
                      "(SELECT note_id FROM note_links WHERE title = ?) ORDER BY title",
                      (note["notebook_id"], note["title"]))
    return [dict(row) for row in rows]


def from_note(db, note):
    """The titles that a note links to, each with the id of the note that has it, or null when none has."""
    rows = db.execute("SELECT note_links.title, target.id FROM note_links LEFT JOIN notes AS target "
                      "ON target.notebook_id = ? AND target.title = note_links.title AND target.deleted_at IS NULL "
                      "WHERE note_links.note_id = ? ORDER BY note_links.title", (note["notebook_id"], note["id"]))
    return [dict(row) for row in rows]


def broken(db, notebook_id):
    """The links of a notebook that lead nowhere."""
    rows = db.execute("SELECT notes.id, notes.title, note_links.title AS missing FROM note_links "
                      "JOIN notes ON notes.id = note_links.note_id "
                      "LEFT JOIN notes AS target ON target.notebook_id = notes.notebook_id "
                      "AND target.title = note_links.title AND target.deleted_at IS NULL "
                      "WHERE notes.notebook_id = ? AND notes.deleted_at IS NULL AND target.id IS NULL "
                      "ORDER BY notes.title, missing", (notebook_id,))
    return [dict(row) for row in rows]
