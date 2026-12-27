-- The stops of the van. A loan can begin and end at one, and a hold can be picked up there, so the columns that named a
-- branch name a place now. SQLite can't drop a REFERENCES, so both tables are made anew.
CREATE TABLE stops (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    first_visit TEXT NOT NULL,
    every_weeks INTEGER NOT NULL CHECK (every_weeks BETWEEN 1 AND 8),
    arrives TEXT NOT NULL,
    leaves TEXT NOT NULL
);

-- Visits that aren't on the day of their round. planned_for is empty if the visit was cancelled.
CREATE TABLE changed_visits (
    stop TEXT NOT NULL REFERENCES stops (code),
    round_day TEXT NOT NULL,
    planned_for TEXT,
    PRIMARY KEY (stop, round_day),
    UNIQUE (stop, planned_for)
);

ALTER TABLE loans RENAME TO loans_before;
DROP INDEX one_open_loan;
DROP INDEX loans_by_due_day;
DROP INDEX loans_by_reader;
CREATE TABLE loans (
    id INTEGER PRIMARY KEY,
    barcode TEXT NOT NULL REFERENCES copies (barcode),
    reader TEXT NOT NULL REFERENCES readers (number),
    lent_at TEXT NOT NULL,
    lent_on TEXT NOT NULL,
    due_on TEXT NOT NULL,
    renewals INTEGER NOT NULL DEFAULT 0,
    back_at TEXT,
    back_on TEXT
);
INSERT INTO loans SELECT id, barcode, reader, lent_at, lent_on, due_on, renewals, back_at, back_on FROM loans_before;
DROP TABLE loans_before;
CREATE UNIQUE INDEX one_open_loan ON loans (barcode) WHERE back_on IS NULL;
CREATE INDEX loans_by_due_day ON loans (due_on) WHERE back_on IS NULL;
CREATE INDEX loans_by_reader ON loans (reader) WHERE back_on IS NULL;

ALTER TABLE holds RENAME TO holds_before;
DROP INDEX one_ready_hold;
DROP INDEX holds_by_pickup;
CREATE TABLE holds (
    id INTEGER PRIMARY KEY,
    barcode TEXT NOT NULL REFERENCES copies (barcode),
    reader TEXT NOT NULL REFERENCES readers (number),
    pickup TEXT NOT NULL,
    placed_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'ready', 'collected', 'lapsed', 'cancelled')),
    ready_on TEXT,
    keep_until TEXT,
    CHECK (status <> 'ready' OR (ready_on IS NOT NULL AND keep_until IS NOT NULL))
);
INSERT INTO holds SELECT id, barcode, reader, pickup, placed_on, status, ready_on, keep_until FROM holds_before;
DROP TABLE holds_before;
CREATE UNIQUE INDEX one_ready_hold ON holds (barcode) WHERE status = 'ready';
CREATE INDEX holds_by_pickup ON holds (pickup, status);
