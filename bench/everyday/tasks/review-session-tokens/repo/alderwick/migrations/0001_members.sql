CREATE TABLE members (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    plan TEXT NOT NULL,
    active INTEGER NOT NULL,
    password_hash TEXT NOT NULL
);

CREATE TABLE invitations (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    plan TEXT NOT NULL,
    invited_by INTEGER NOT NULL REFERENCES members (id),
    at TEXT NOT NULL,
    accepted_at TEXT
);

CREATE TABLE outbox (
    id INTEGER PRIMARY KEY,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    text TEXT NOT NULL,
    at TEXT NOT NULL
);

CREATE TABLE cookie_sessions (
    digest TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members (id),
    csrf TEXT NOT NULL,
    signed_in_at TEXT NOT NULL
);

CREATE INDEX cookie_sessions_by_member ON cookie_sessions (member_id);
