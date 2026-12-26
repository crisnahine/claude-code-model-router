-- Security asks what one person did in a week.

-- migrate:up
CREATE INDEX audit_log_user_idx ON audit_log (user_id, at);

-- migrate:down
DROP INDEX audit_log_user_idx;
