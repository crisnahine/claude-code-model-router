-- A hold is on a title or on one copy. SQLite can't drop a NOT NULL, so the table is made anew.
ALTER TABLE holds RENAME TO holds_before;
DROP INDEX holds_by_copy;

CREATE TABLE holds (
    id INTEGER PRIMARY KEY,
    reader TEXT NOT NULL,
    title_id INTEGER REFERENCES titles (id),
    copy_id INTEGER REFERENCES copies (id),
    pickup TEXT NOT NULL REFERENCES branches (code),
    placed_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'ready', 'collected', 'cancelled', 'lapsed')),
    CHECK ((title_id IS NULL) <> (copy_id IS NULL))
);

INSERT INTO holds (id, reader, copy_id, pickup, placed_on, status)
SELECT id, reader, copy_id, pickup, placed_on, status FROM holds_before;
DROP TABLE holds_before;

CREATE INDEX holds_by_copy ON holds (copy_id, status);
CREATE INDEX holds_by_title ON holds (title_id, status);
