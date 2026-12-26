-- The calendar of a depot is the page that is open all day. It asks for one depot and a range of days.

-- migrate:up
CREATE INDEX bookings_depot_starts_idx ON bookings (depot_id, starts_on);
DROP INDEX bookings_starts_idx;

-- migrate:down
CREATE INDEX bookings_starts_idx ON bookings (starts_on);
DROP INDEX bookings_depot_starts_idx;
