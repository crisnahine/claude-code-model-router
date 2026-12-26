-- "Jobs" meant the nightly jobs to half of the team and the mechanics' work to the other half.

-- migrate:up
ALTER TABLE jobs RENAME TO workshop_jobs;
ALTER TABLE workshop_jobs RENAME COLUMN opened_at TO started_at;
CREATE INDEX workshop_jobs_fault_idx ON workshop_jobs (fault_id);
CREATE INDEX workshop_jobs_open_idx ON workshop_jobs (depot_id) WHERE finished_at IS NULL;

-- migrate:down
DROP INDEX workshop_jobs_open_idx;
DROP INDEX workshop_jobs_fault_idx;
ALTER TABLE workshop_jobs RENAME COLUMN started_at TO opened_at;
ALTER TABLE workshop_jobs RENAME TO jobs;
