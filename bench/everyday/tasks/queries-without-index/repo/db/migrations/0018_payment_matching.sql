-- The bank file is matched to invoices by the reference on the transfer, and by hand when that fails.

-- migrate:up
CREATE INDEX payments_invoice_idx ON payments (invoice_id);
CREATE INDEX payments_bank_ref_idx ON payments (bank_ref);
CREATE INDEX payments_received_idx ON payments (received_on);

-- migrate:down
DROP INDEX payments_received_idx;
DROP INDEX payments_bank_ref_idx;
DROP INDEX payments_invoice_idx;
