-- Both are worked out from the text of a note each time it is saved (notes.py, _index).
CREATE TABLE note_words (
    word TEXT NOT NULL,
    note_id INTEGER NOT NULL REFERENCES notes (id) ON DELETE CASCADE,
    PRIMARY KEY (word, note_id)
) WITHOUT ROWID;

CREATE TABLE note_tags (
    note_id INTEGER NOT NULL REFERENCES notes (id) ON DELETE CASCADE,
    tag TEXT NOT NULL,
    PRIMARY KEY (note_id, tag)
) WITHOUT ROWID;

CREATE INDEX note_words_note ON note_words (note_id);
