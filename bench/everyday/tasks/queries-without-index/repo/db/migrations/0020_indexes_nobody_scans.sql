-- No scans in pg_stat_user_indexes over the first quarter of 2026. Together they were 11 GB and slowed every write.

-- migrate:up
DROP INDEX bookings_status_idx;
DROP INDEX customers_name_idx;
DROP INDEX customers_email_idx;
DROP INDEX jobs_asset_idx;
DROP INDEX audit_log_entity_idx;

-- migrate:down
CREATE INDEX audit_log_entity_idx ON audit_log (entity, entity_id);
CREATE INDEX jobs_asset_idx ON workshop_jobs (asset_id);
CREATE INDEX customers_email_idx ON customers (email);
CREATE INDEX customers_name_idx ON customers (name);
CREATE INDEX bookings_status_idx ON bookings (status);
