CREATE TABLE IF NOT EXISTS users (
    id            TEXT PRIMARY KEY,          -- S-104, T-2001, C-31
    kind          TEXT NOT NULL,             -- staff, tenant or contractor
    email         TEXT NOT NULL UNIQUE,      -- in lower case
    name          TEXT NOT NULL,
    salt          TEXT NOT NULL,
    password      TEXT NOT NULL,             -- a digest
    role          TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'active',
    failures      INTEGER NOT NULL DEFAULT 0,
    locked_until  TEXT,
    note          TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    token       TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users (id),
    expires_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_keys (
    id          TEXT PRIMARY KEY,
    owner_id    TEXT NOT NULL REFERENCES users (id),
    label       TEXT NOT NULL,
    salt        TEXT NOT NULL,
    secret      TEXT NOT NULL,               -- a digest
    revoked_at  TEXT
);
