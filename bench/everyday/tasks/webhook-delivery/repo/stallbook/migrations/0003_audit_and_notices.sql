-- The audit log is a chain: each row's digest covers the digest before it.
CREATE TABLE audit_log (
    seq     INTEGER PRIMARY KEY,
    event   TEXT NOT NULL,
    digest  TEXT NOT NULL
);

INSERT INTO cursors (name, seq) VALUES ('audit', 0);

CREATE TABLE notices (
    id         TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,
    recipient  TEXT NOT NULL,
    subject    TEXT NOT NULL,
    body       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    sent_at    TEXT,
    tries      INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX notices_unsent ON notices (sent_at, created_at);
