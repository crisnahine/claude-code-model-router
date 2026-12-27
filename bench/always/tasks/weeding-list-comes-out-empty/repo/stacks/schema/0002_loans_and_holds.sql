CREATE TABLE loans (
    id INTEGER PRIMARY KEY,
    copy_id INTEGER NOT NULL REFERENCES copies (id),
    reader TEXT NOT NULL,
    branch TEXT NOT NULL REFERENCES branches (code),
    lent_on TEXT NOT NULL,
    due_on TEXT NOT NULL,
    renewed INTEGER NOT NULL DEFAULT 0,
    returned_on TEXT
);

CREATE INDEX loans_by_copy ON loans (copy_id, lent_on);

CREATE TABLE holds (
    id INTEGER PRIMARY KEY,
    reader TEXT NOT NULL,
    copy_id INTEGER NOT NULL REFERENCES copies (id),
    pickup TEXT NOT NULL REFERENCES branches (code),
    placed_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'ready', 'collected', 'cancelled', 'lapsed'))
);

CREATE INDEX holds_by_copy ON holds (copy_id, status);
