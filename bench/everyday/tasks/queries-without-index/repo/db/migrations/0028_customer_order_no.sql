-- The term that customers use, see docs/glossary.md.

-- migrate:up
ALTER TABLE bookings RENAME COLUMN po_number TO customer_order_no;

-- migrate:down
ALTER TABLE bookings RENAME COLUMN customer_order_no TO po_number;
