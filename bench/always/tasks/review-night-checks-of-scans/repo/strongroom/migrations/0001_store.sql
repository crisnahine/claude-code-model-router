CREATE TABLE items (
    id INTEGER PRIMARY KEY,
    reference TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    closed_until INTEGER                 -- the last year in which it is closed, or empty
);

CREATE TABLE scans (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES items (id),
    number INTEGER NOT NULL,             -- 1 for the first scan of an item
    digest TEXT NOT NULL,
    algorithm TEXT NOT NULL,             -- sha256, or md5 for what came from the old system
    bytes INTEGER NOT NULL,
    added_at TEXT NOT NULL,
    UNIQUE (item_id, number)
);

CREATE TABLE events (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    what TEXT NOT NULL,
    scan_id INTEGER REFERENCES scans (id),
    note TEXT NOT NULL DEFAULT ''
);

CREATE INDEX events_by_time ON events (at);

CREATE TABLE outbox (
    id INTEGER PRIMARY KEY,
    queued_at TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    sent_at TEXT
);
