CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    credit INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE performances (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL
);

CREATE TABLE seats (
    id INTEGER PRIMARY KEY,
    performance_id INTEGER NOT NULL REFERENCES performances (id),
    row TEXT NOT NULL,
    number INTEGER NOT NULL,
    price INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'free',
    held_by INTEGER REFERENCES customers (id),
    held_until TEXT,
    UNIQUE (performance_id, row, number)
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    performance_id INTEGER NOT NULL REFERENCES performances (id),
    payment_ref TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    seat_id INTEGER NOT NULL REFERENCES seats (id),
    price INTEGER NOT NULL,
    returned_at TEXT
);

CREATE INDEX tickets_by_order ON tickets (order_id);

CREATE TABLE waiting_list (
    id INTEGER PRIMARY KEY,
    performance_id INTEGER NOT NULL REFERENCES performances (id),
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    party INTEGER NOT NULL CHECK (party BETWEEN 1 AND 6),
    noted_at TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    UNIQUE (performance_id, customer_id)
);

CREATE TABLE outbox (
    id INTEGER PRIMARY KEY,
    address TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    queued_at TEXT NOT NULL
);
