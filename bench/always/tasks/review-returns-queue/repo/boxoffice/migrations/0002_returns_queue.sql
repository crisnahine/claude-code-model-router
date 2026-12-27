CREATE TABLE queue_entries (
    id INTEGER PRIMARY KEY,
    performance_id INTEGER NOT NULL REFERENCES performances (id),
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    party INTEGER NOT NULL CHECK (party BETWEEN 1 AND 6),
    queued_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting',
    missed INTEGER NOT NULL DEFAULT 0
);

CREATE UNIQUE INDEX one_place_in_the_queue ON queue_entries (performance_id, customer_id)
    WHERE status IN ('waiting', 'offered');

CREATE TABLE offers (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES queue_entries (id),
    total INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    made_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE INDEX open_offers ON offers (expires_at) WHERE status = 'open';

CREATE TABLE offer_seats (
    offer_id INTEGER NOT NULL REFERENCES offers (id),
    seat_id INTEGER NOT NULL REFERENCES seats (id),
    PRIMARY KEY (offer_id, seat_id)
);

-- The phone list moves into the queue.
INSERT INTO queue_entries (performance_id, customer_id, party, queued_at)
SELECT performance_id, customer_id, party, noted_at
FROM waiting_list
ORDER BY noted_at, id;

DROP TABLE waiting_list;
