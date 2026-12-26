-- A link is by title, so it may point to a note that nobody has written yet.
CREATE TABLE note_links (
    note_id INTEGER NOT NULL REFERENCES notes (id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    PRIMARY KEY (note_id, title)
) WITHOUT ROWID;

ALTER TABLE notes ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0;
