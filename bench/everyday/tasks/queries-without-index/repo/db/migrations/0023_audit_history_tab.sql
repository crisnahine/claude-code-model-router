-- The history tab of a booking took 40 seconds since the clean-up in 0020. It opens once a month or so per desk, which
-- the counts for that quarter didn't show.

-- migrate:up
CREATE INDEX audit_log_entity_at_idx ON audit_log (entity, entity_id, at);

-- migrate:down
DROP INDEX audit_log_entity_at_idx;
