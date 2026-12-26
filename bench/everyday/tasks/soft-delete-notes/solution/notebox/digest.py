"""The mail that the members of a notebook get on Monday morning. cron pipes it into the mail program."""
from notebox import links, times


def week(db, notebook_id, now):
    """What happened in a notebook in the seven days before `now`, as text."""
    since = times.days_before(now, 7)
    name = db.execute("SELECT name FROM notebooks WHERE id = ?", (notebook_id,)).fetchone()["name"]
    total = db.execute("SELECT count(*) FROM notes WHERE notebook_id = ? AND deleted_at IS NULL",
                       (notebook_id,)).fetchone()[0]
    new = db.execute("SELECT notes.id, title, people.name AS author FROM notes JOIN people ON people.id = author_id "
                     "WHERE notebook_id = ? AND deleted_at IS NULL AND created_at > ? AND created_at <= ? "
                     "ORDER BY created_at, notes.id",
                     (notebook_id, since, now)).fetchall()
    changed = db.execute("SELECT id, title FROM notes WHERE notebook_id = ? AND deleted_at IS NULL "
                         "AND created_at <= ? AND updated_at > ? AND updated_at <= ? ORDER BY updated_at, id",
                         (notebook_id, since, since, now)).fetchall()
    lines = [f"{name}: {total} notes", ""]
    lines += ["New this week:"] + [f"  {note['title']} ({note['author']}, note {note['id']})" for note in new]
    lines += ["", "Changed this week:"] + [f"  {note['title']} (note {note['id']})" for note in changed]
    lost = links.broken(db, notebook_id)
    if lost:
        lines += ["", "Links that lead nowhere:"] + [f"  {link['title']} -> {link['missing']}" for link in lost]
    return "\n".join(lines) + "\n"
