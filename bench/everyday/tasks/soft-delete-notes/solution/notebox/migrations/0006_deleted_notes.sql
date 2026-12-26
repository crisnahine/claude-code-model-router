-- A deleted note keeps its row and all that belongs to it, so that it can be restored. Its title is free meanwhile.
ALTER TABLE notes ADD COLUMN deleted_at TEXT;

DROP INDEX notes_title;
CREATE UNIQUE INDEX notes_title ON notes (notebook_id, title) WHERE deleted_at IS NULL;
