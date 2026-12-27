CREATE TABLE invoices (
    id         TEXT PRIMARY KEY,
    booking_id TEXT NOT NULL REFERENCES bookings (id),
    status     TEXT NOT NULL,
    total      INTEGER NOT NULL,
    issued_at  TEXT NOT NULL,
    paid_at    TEXT
);

CREATE INDEX invoices_by_booking ON invoices (booking_id);

CREATE TABLE invoice_lines (
    invoice_id  TEXT NOT NULL REFERENCES invoices (id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    text        TEXT NOT NULL,
    amount      INTEGER NOT NULL,
    ledger_code TEXT NOT NULL,
    PRIMARY KEY (invoice_id, position)
);
