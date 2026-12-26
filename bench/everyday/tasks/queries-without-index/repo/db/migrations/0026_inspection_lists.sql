-- The inspectors plan by the day an inspection is due, and look back at their own work.

-- migrate:up
CREATE INDEX assets_inspection_due_idx ON assets (inspection_due_on) WHERE retired_on IS NULL;
CREATE INDEX inspections_inspector_idx ON inspections (inspector_id, done_on);

-- migrate:down
DROP INDEX inspections_inspector_idx;
DROP INDEX assets_inspection_due_idx;
