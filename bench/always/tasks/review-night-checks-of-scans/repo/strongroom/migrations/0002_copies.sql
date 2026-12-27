CREATE TABLE copies (
    id INTEGER PRIMARY KEY,
    scan_id INTEGER NOT NULL REFERENCES scans (id),
    place TEXT NOT NULL CHECK (place IN ('vault', 'mirror')),
    written_at TEXT NOT NULL,
    checked_at TEXT,                     -- for the checks that we want to have one day
    UNIQUE (scan_id, place)
);

INSERT INTO copies (scan_id, place, written_at) SELECT id, 'vault', added_at FROM scans;
