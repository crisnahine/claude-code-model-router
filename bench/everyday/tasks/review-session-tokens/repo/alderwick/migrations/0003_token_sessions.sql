CREATE TABLE token_sessions (
    id INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members (id),
    signed_in_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    ended_at TEXT
);

CREATE INDEX token_sessions_by_member ON token_sessions (member_id);

CREATE TABLE refresh_tokens (
    digest TEXT PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES token_sessions (id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    used_at TEXT
);

CREATE INDEX refresh_tokens_by_session ON refresh_tokens (session_id);
