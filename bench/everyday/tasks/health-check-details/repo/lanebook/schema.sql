CREATE TABLE slots (
    id          TEXT PRIMARY KEY,          -- mill-20261207T0700
    pool        TEXT NOT NULL,
    starts_at   TEXT NOT NULL,             -- all times in UTC, 2026-12-07T07:00:00Z
    ends_at     TEXT NOT NULL,
    kind        TEXT NOT NULL,
    lanes       TEXT NOT NULL              -- the open lanes, with a blank between them
);
CREATE INDEX slots_by_day ON slots (pool, starts_at);

CREATE TABLE bookings (
    id            INTEGER PRIMARY KEY,
    slot          TEXT NOT NULL REFERENCES slots (id),
    lane          TEXT NOT NULL,
    name          TEXT NOT NULL,
    price_cents   INTEGER NOT NULL,
    booked_at     TEXT NOT NULL,
    cancelled_at  TEXT,
    charged       INTEGER NOT NULL DEFAULT 1   -- 0 once it was cancelled in time
);
CREATE INDEX bookings_by_slot ON bookings (slot, lane);

CREATE TABLE passes (
    id           INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    price_cents  INTEGER NOT NULL,
    sold_at      TEXT NOT NULL
);

CREATE TABLE visits (
    pass  INTEGER NOT NULL REFERENCES passes (id),
    day   TEXT NOT NULL,                   -- the day on the wall in Merrowdale
    at    TEXT NOT NULL,
    PRIMARY KEY (pass, day)
);

CREATE TABLE outbox (
    id          INTEGER PRIMARY KEY,
    kind        TEXT NOT NULL,             -- booked, cancelled
    booking     INTEGER NOT NULL REFERENCES bookings (id),
    created_at  TEXT NOT NULL,
    sent_at     TEXT
);
