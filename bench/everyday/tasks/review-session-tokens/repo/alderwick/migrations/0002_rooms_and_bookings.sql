CREATE TABLE rooms (
    id INTEGER PRIMARY KEY,
    house TEXT NOT NULL,
    name TEXT NOT NULL,
    seats INTEGER NOT NULL,
    -- Half credits for an hour: 1 for a phone booth, 6 for the board room.
    half_credits INTEGER NOT NULL,
    in_use INTEGER NOT NULL DEFAULT 1,
    UNIQUE (house, name)
);

CREATE TABLE bookings (
    id INTEGER PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES rooms (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    booked_at TEXT NOT NULL,
    -- free: cancelled in time. late: cancelled, but it counts all the same.
    cancelled TEXT CHECK (cancelled IN ('free', 'late'))
);

CREATE INDEX bookings_by_room ON bookings (room_id, starts_at);
CREATE INDEX bookings_by_member ON bookings (member_id, starts_at);

CREATE TABLE invoices (
    id INTEGER PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members (id),
    month TEXT NOT NULL,
    plan_price INTEGER NOT NULL,
    eighths_over INTEGER NOT NULL,
    amount INTEGER NOT NULL,
    at TEXT NOT NULL,
    UNIQUE (member_id, month)
);
