-- One row per event and endpoint. It holds all that a replay needs, since the event itself is deleted after two weeks,
-- and it has no foreign key: a dead letter outlives both its event and its endpoint.
CREATE TABLE webhook_deliveries (
    id              TEXT PRIMARY KEY,
    endpoint_id     TEXT NOT NULL,
    seq             INTEGER NOT NULL,
    event_id        TEXT NOT NULL,
    event_type      TEXT NOT NULL,
    subject         TEXT NOT NULL,
    body            BLOB NOT NULL,
    status          TEXT NOT NULL,
    reason          TEXT,
    attempts        INTEGER NOT NULL DEFAULT 0,
    tries           INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL,
    next_attempt_at TEXT,
    last_attempt_at TEXT,
    last_status     INTEGER,
    finished_at     TEXT
);

CREATE INDEX webhook_deliveries_open ON webhook_deliveries (status, endpoint_id, subject, seq);
CREATE INDEX webhook_deliveries_by_endpoint ON webhook_deliveries (endpoint_id, id);

-- Partners have the events up to now from the API, so the sending starts after them.
INSERT INTO cursors (name, seq) SELECT 'webhooks', COALESCE(MAX(seq), 0) FROM events;
