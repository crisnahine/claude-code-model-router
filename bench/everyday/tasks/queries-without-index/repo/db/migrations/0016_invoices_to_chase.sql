-- Credit control works from the invoices that still have to be paid, by the day they are due.

-- migrate:up
CREATE INDEX invoices_unpaid_idx ON invoices (due_on) WHERE status IN ('issued', 'overdue');

-- migrate:down
DROP INDEX invoices_unpaid_idx;
