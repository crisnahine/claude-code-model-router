CREATE TABLE IF NOT EXISTS tenants (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    email          TEXT,
    phone          TEXT,
    address        TEXT,
    born           TEXT,                     -- YYYY-MM-DD
    support_needs  TEXT,                     -- what we must know on a visit
    status         TEXT NOT NULL DEFAULT 'active',
    changed_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS tenants_status ON tenants (status);
