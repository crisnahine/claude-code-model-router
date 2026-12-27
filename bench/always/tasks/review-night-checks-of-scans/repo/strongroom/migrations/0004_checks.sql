-- A copy is good or damaged now. checked_at was never filled and goes away: the checks have a table of their own. The SQLite
-- on our server can't drop a column, so copies is made anew.
CREATE TABLE copies_new (
    id INTEGER PRIMARY KEY,
    scan_id INTEGER NOT NULL REFERENCES scans (id),
    place TEXT NOT NULL CHECK (place IN ('vault', 'mirror')),
    written_at TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'good' CHECK (state IN ('good', 'damaged'))
);

INSERT INTO copies_new (id, scan_id, place, written_at)
SELECT id, scan_id, place, written_at FROM copies;

DROP TABLE copies;
ALTER TABLE copies_new RENAME TO copies;
CREATE INDEX copies_by_state ON copies (state) WHERE state = 'damaged';

CREATE TABLE checks (
    id INTEGER PRIMARY KEY,
    scan_id INTEGER NOT NULL REFERENCES scans (id),
    place TEXT NOT NULL CHECK (place IN ('vault', 'mirror')),
    checked_at TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('good', 'altered', 'missing', 'unreadable'))
);

CREATE INDEX checks_by_scan ON checks (scan_id, place, checked_at);
CREATE INDEX checks_by_time ON checks (checked_at);
