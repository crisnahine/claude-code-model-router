-- The machine card shows what is still wrong with a machine. The workshop's list shows the newest reports first.

-- migrate:up
CREATE INDEX faults_open_idx ON faults (asset_id) WHERE closed_at IS NULL;
CREATE INDEX faults_reported_idx ON faults (reported_at);

-- migrate:down
DROP INDEX faults_reported_idx;
DROP INDEX faults_open_idx;
