CREATE TABLE reminders (
    id INTEGER PRIMARY KEY,
    note_id INTEGER NOT NULL REFERENCES notes (id) ON DELETE CASCADE,
    person_id INTEGER NOT NULL REFERENCES people (id) ON DELETE CASCADE,
    due_at TEXT NOT NULL,
    sent_at TEXT
);

CREATE INDEX reminders_due ON reminders (due_at) WHERE sent_at IS NULL;
