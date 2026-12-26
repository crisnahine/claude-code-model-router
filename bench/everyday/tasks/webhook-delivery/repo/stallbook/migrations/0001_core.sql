-- Markets, traders, bookings, and what everything else leans on: ID counters and the event log.

CREATE TABLE counters (
    prefix TEXT PRIMARY KEY,
    last   INTEGER NOT NULL
);

CREATE TABLE markets (
    id       TEXT PRIMARY KEY,
    name     TEXT NOT NULL UNIQUE,
    town     TEXT NOT NULL,
    weekday  INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    opens    TEXT NOT NULL,
    closes   TEXT NOT NULL
);

CREATE TABLE pitches (
    market_id TEXT NOT NULL REFERENCES markets (id),
    code      TEXT NOT NULL,
    metres    INTEGER NOT NULL CHECK (metres > 0),
    power     INTEGER NOT NULL DEFAULT 0,
    corner    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (market_id, code)
);

CREATE TABLE market_closures (
    market_id TEXT NOT NULL REFERENCES markets (id),
    day       TEXT NOT NULL,
    reason    TEXT NOT NULL,
    PRIMARY KEY (market_id, day)
);

CREATE TABLE traders (
    id            TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    trade         TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    risk_score    INTEGER NOT NULL DEFAULT 0,
    flagged       INTEGER NOT NULL DEFAULT 0,
    registered_at TEXT NOT NULL
);

CREATE TABLE bookings (
    id         TEXT PRIMARY KEY,
    market_id  TEXT NOT NULL REFERENCES markets (id),
    pitch      TEXT NOT NULL,
    day        TEXT NOT NULL,
    trader_id  TEXT NOT NULL REFERENCES traders (id),
    status     TEXT NOT NULL,
    price      INTEGER NOT NULL,
    source     TEXT NOT NULL,
    held_until TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX bookings_by_place ON bookings (market_id, day, pitch);

-- seq is the order in which things happened. It is never reused, also after old events are deleted.
CREATE TABLE events (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    id          TEXT NOT NULL UNIQUE,
    type        TEXT NOT NULL,
    subject     TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    data        TEXT NOT NULL
);

CREATE INDEX events_by_time ON events (occurred_at);

-- How far each reader of the event log has come.
CREATE TABLE cursors (
    name TEXT PRIMARY KEY,
    seq  INTEGER NOT NULL
);
