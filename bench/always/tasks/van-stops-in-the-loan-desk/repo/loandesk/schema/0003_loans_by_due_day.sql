CREATE INDEX loans_by_due_day ON loans (due_on) WHERE back_on IS NULL;
CREATE INDEX loans_by_reader ON loans (reader) WHERE back_on IS NULL;
