ALTER TABLE scans ADD COLUMN withdrawn_at TEXT;
ALTER TABLE scans ADD COLUMN withdrawn_why TEXT;

CREATE INDEX scans_by_withdrawal ON scans (withdrawn_at) WHERE withdrawn_at IS NOT NULL;
