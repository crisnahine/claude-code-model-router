"""Who did what. The list is how people find out where a note went."""


def record(db, now, person, verb, note):
    db.execute("INSERT INTO activity (at, notebook_id, person, verb, note_id, title) VALUES (?, ?, ?, ?, ?, ?)",
               (now, note["notebook_id"], person, verb, note["id"], note["title"]))


def latest(db, notebook_id, limit=50):
    """The last things that happened in a notebook, the newest first."""
    rows = db.execute("SELECT at, person, verb, note_id, title FROM activity WHERE notebook_id = ? "
                      "ORDER BY at DESC, id DESC LIMIT ?", (notebook_id, limit))
    return [dict(row) for row in rows]
