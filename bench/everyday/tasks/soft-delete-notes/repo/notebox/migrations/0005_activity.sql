-- One line for each thing that somebody did. It has the title as it was then and no reference to the note, so that it
-- outlives it.
CREATE TABLE activity (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    notebook_id INTEGER NOT NULL REFERENCES notebooks (id) ON DELETE CASCADE,
    person TEXT NOT NULL,
    verb TEXT NOT NULL,
    note_id INTEGER NOT NULL,
    title TEXT NOT NULL
);

CREATE INDEX activity_notebook ON activity (notebook_id, at);
