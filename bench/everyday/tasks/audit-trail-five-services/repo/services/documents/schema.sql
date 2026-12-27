CREATE TABLE IF NOT EXISTS documents (
    id           TEXT PRIMARY KEY,
    tenant_id    TEXT NOT NULL,
    file_name    TEXT NOT NULL,                   -- as the person named it
    type         TEXT NOT NULL,
    bytes        INTEGER NOT NULL,
    blob_key     TEXT NOT NULL,
    on_hold      INTEGER NOT NULL DEFAULT 0,      -- 1 while a dispute needs it
    uploaded_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS links (
    token        TEXT PRIMARY KEY,
    document_id  TEXT NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    expires_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS documents_tenant ON documents (tenant_id);
