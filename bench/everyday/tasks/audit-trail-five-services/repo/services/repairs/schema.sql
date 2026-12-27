CREATE TABLE IF NOT EXISTS tickets (
    id             TEXT PRIMARY KEY,
    tenant_id      TEXT NOT NULL,
    description    TEXT NOT NULL,
    priority       TEXT NOT NULL,
    status         TEXT NOT NULL,
    access_code    TEXT,                          -- for the key safe or the door, gone when the ticket closes
    contractor_id  TEXT,
    opened_at      TEXT NOT NULL,
    changed_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notes (
    ticket_id  TEXT NOT NULL REFERENCES tickets (id),
    author     TEXT NOT NULL,
    text       TEXT NOT NULL,
    at         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS notes_ticket ON notes (ticket_id);
