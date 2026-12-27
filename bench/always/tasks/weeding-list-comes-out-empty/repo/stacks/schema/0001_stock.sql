CREATE TABLE branches (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

INSERT INTO branches (code, name) VALUES
    ('HAR', 'Harbour Street'),
    ('MIL', 'Millbrook'),
    ('OXL', 'Oxley Green'),
    ('STA', 'Station Road');

CREATE TABLE titles (
    id INTEGER PRIMARY KEY,
    call_number TEXT NOT NULL,
    author TEXT NOT NULL,
    title TEXT NOT NULL,
    keep INTEGER NOT NULL DEFAULT 0 CHECK (keep IN (0, 1))
);

CREATE TABLE copies (
    id INTEGER PRIMARY KEY,
    barcode TEXT NOT NULL UNIQUE,
    title_id INTEGER NOT NULL REFERENCES titles (id),
    branch TEXT NOT NULL REFERENCES branches (code),
    bought_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'on shelf'
        CHECK (status IN ('on shelf', 'on loan', 'set aside', 'missing', 'withdrawn'))
);

CREATE INDEX copies_by_title ON copies (title_id);
