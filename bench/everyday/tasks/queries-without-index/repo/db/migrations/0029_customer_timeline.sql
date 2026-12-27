-- The customer card shows bookings by their start. One index for that in place of the plain one.

-- migrate:up
CREATE INDEX bookings_customer_starts_idx ON bookings (customer_id, starts_on);
DROP INDEX bookings_customer_idx;

-- migrate:down
CREATE INDEX bookings_customer_idx ON bookings (customer_id);
DROP INDEX bookings_customer_starts_idx;
