-- Expired sessions go every night. Until now they were left, and there were 4 million of them.

-- migrate:up
DELETE FROM sessions WHERE expires_at < now();
CREATE INDEX sessions_expires_idx ON sessions (expires_at);

-- migrate:down
DROP INDEX sessions_expires_idx;
