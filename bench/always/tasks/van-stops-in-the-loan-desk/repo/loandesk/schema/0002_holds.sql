CREATE TABLE holds (
    id INTEGER PRIMARY KEY,
    barcode TEXT NOT NULL REFERENCES copies (barcode),
    reader TEXT NOT NULL REFERENCES readers (number),
    pickup TEXT NOT NULL REFERENCES branches (code),
    placed_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'ready', 'collected', 'lapsed', 'cancelled')),
    ready_on TEXT,
    keep_until TEXT,
    CHECK (status <> 'ready' OR (ready_on IS NOT NULL AND keep_until IS NOT NULL))
);

CREATE UNIQUE INDEX one_ready_hold ON holds (barcode) WHERE status = 'ready';
CREATE INDEX holds_by_pickup ON holds (pickup, status);
