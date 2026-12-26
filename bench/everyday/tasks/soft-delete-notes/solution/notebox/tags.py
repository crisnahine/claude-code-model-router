"""Tags come from the text of the notes, so there is nothing to create or delete here."""


def counts(db, notebook_id):
    """Each tag of a notebook with the number of notes that have it, the most used first."""
    rows = db.execute("SELECT tag, count(*) AS notes FROM note_tags JOIN notes ON notes.id = note_id "
                      "WHERE notebook_id = ? AND deleted_at IS NULL GROUP BY tag ORDER BY notes DESC, tag",
                      (notebook_id,))
    return [dict(row) for row in rows]


def alike(db, person, start):
    """The tags that begin with some letters, in all notebooks of a person, for the box that completes them."""
    rows = db.execute("SELECT DISTINCT tag FROM note_tags WHERE substr(tag, 1, ?) = ? AND note_id IN "
                      "(SELECT notes.id FROM notes JOIN members USING (notebook_id) JOIN people "
                      "ON people.id = members.person_id WHERE people.name = ? AND notes.deleted_at IS NULL) "
                      "ORDER BY tag LIMIT 10",
                      (len(start), start.casefold(), person))
    return [row["tag"] for row in rows]
