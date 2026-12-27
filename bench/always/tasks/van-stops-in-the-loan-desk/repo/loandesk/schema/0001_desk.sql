CREATE TABLE branches (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE open_weekdays (
    branch TEXT NOT NULL REFERENCES branches (code),
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    PRIMARY KEY (branch, weekday)
);

INSERT INTO branches (code, name) VALUES
    ('TAR', 'Tarnbeck'),
    ('HOL', 'Hollin Bank'),
    ('SKE', 'Skelbeck');

INSERT INTO open_weekdays (branch, weekday) VALUES
    ('TAR', 0), ('TAR', 1), ('TAR', 2), ('TAR', 3), ('TAR', 4), ('TAR', 5),
    ('HOL', 1), ('HOL', 2), ('HOL', 4), ('HOL', 5),
    ('SKE', 0), ('SKE', 3), ('SKE', 4);

-- branch is empty for a day on which all of them are closed
CREATE TABLE closing_days (
    id INTEGER PRIMARY KEY,
    day TEXT NOT NULL,
    branch TEXT REFERENCES branches (code),
    reason TEXT NOT NULL
);

CREATE INDEX closing_days_by_day ON closing_days (day);

CREATE TABLE copies (
    barcode TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('book', 'new', 'film', 'music')),
    branch TEXT NOT NULL REFERENCES branches (code),
    title TEXT NOT NULL
);

CREATE TABLE readers (
    number TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE loans (
    id INTEGER PRIMARY KEY,
    barcode TEXT NOT NULL REFERENCES copies (barcode),
    reader TEXT NOT NULL REFERENCES readers (number),
    lent_at TEXT NOT NULL REFERENCES branches (code),
    lent_on TEXT NOT NULL,
    due_on TEXT NOT NULL,
    renewals INTEGER NOT NULL DEFAULT 0,
    back_at TEXT REFERENCES branches (code),
    back_on TEXT
);

CREATE UNIQUE INDEX one_open_loan ON loans (barcode) WHERE back_on IS NULL;
