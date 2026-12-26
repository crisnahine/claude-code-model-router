-- The mail sender looks every ten seconds for what is still to be sent.

-- migrate:up
CREATE INDEX outbox_pending_idx ON outbox (created_at) WHERE sent_at IS NULL;

-- migrate:down
DROP INDEX outbox_pending_idx;
