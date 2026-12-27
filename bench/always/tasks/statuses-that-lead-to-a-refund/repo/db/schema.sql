CREATE TABLE IF NOT EXISTS sessions (
    id        TEXT PRIMARY KEY,            -- B2-2027-03
    held_on   TEXT NOT NULL,
    places    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS registrations (
    id         INTEGER PRIMARY KEY,
    candidate  TEXT NOT NULL,
    session    TEXT NOT NULL REFERENCES sessions (id),
    status     TEXT NOT NULL,              -- regdesk/statuses.py
    company    TEXT,                       -- set when an employer registered the candidate and gets the invoice
    reference  TEXT UNIQUE,                -- what the candidate writes on the bank transfer
    paid_cents INTEGER NOT NULL DEFAULT 0,
    due_on     TEXT,                       -- payment is due, or the offer of a place ends
    changed_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS history (
    registration INTEGER NOT NULL,
    status       TEXT NOT NULL,
    note         TEXT NOT NULL,
    at           TEXT NOT NULL
);
