"""Finds notes by the words in them, through the index in note_words."""
from notebox import text
from notebox.errors import Invalid

MOST = 50


def search(db, person, query):
    """The notes with every word of the query, in all notebooks of a person. A word that ends with * stands for all
    words that begin so. Notes with a word in the title come first, then the one that changed last."""
    parts = query.casefold().split()
    wanted = []
    for part in parts:
        for word in sorted(text.words(part)):
            wanted.append((word, part.endswith("*")))
    if not wanted:
        raise Invalid("a search needs at least one word that isn't a small one such as `the`")
    sql = ("SELECT notes.id, notes.title, notes.body, notes.updated_at, notebooks.name AS notebook FROM notes "
           "JOIN notebooks ON notebooks.id = notes.notebook_id "
           "JOIN members ON members.notebook_id = notebooks.id "
           "JOIN people ON people.id = members.person_id WHERE people.name = ? AND notes.deleted_at IS NULL")
    values = [person]
    for word, begins in wanted:
        if begins:
            sql += " AND notes.id IN (SELECT note_id FROM note_words WHERE word >= ? AND word < ?)"
            values += [word, word + "\U0010ffff"]
        else:
            sql += " AND notes.id IN (SELECT note_id FROM note_words WHERE word = ?)"
            values.append(word)
    found = [dict(row) for row in db.execute(sql + " ORDER BY notes.updated_at DESC, notes.id DESC", values)]
    first = {word for word, _ in wanted}
    found.sort(key=lambda note: not first & text.words(note["title"]))
    return [{"id": note["id"], "notebook": note["notebook"], "title": note["title"],
             "starts": text.first_line(note["body"]), "updated_at": note["updated_at"]} for note in found[:MOST]]
