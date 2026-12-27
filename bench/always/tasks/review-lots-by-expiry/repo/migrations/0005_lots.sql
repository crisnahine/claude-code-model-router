-- Lots and expiry dates. SQLite can't add a column that is NOT NULL and has no default, so the table is made anew.
CREATE TABLE stock_with_lots (
    pallet INTEGER PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES products (sku),
    place TEXT NOT NULL,
    arrived TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    reserved INTEGER NOT NULL DEFAULT 0,
    lot TEXT NOT NULL,
    expires TEXT,
    hold TEXT
);
INSERT INTO stock_with_lots (pallet, sku, place, arrived, quantity, reserved, lot, expires)
SELECT s.pallet, s.sku, s.place, s.arrived, s.quantity, s.reserved,
       'OLD-' || s.pallet, date(s.arrived, '+' || l.days || ' days')
FROM stock s
JOIN shelf_lives l ON l.sku = s.sku;
DROP TABLE stock;
ALTER TABLE stock_with_lots RENAME TO stock;
CREATE INDEX stock_by_sku ON stock (sku, expires);
CREATE INDEX stock_by_lot ON stock (lot);

ALTER TABLE customers ADD COLUMN min_days INTEGER NOT NULL DEFAULT 0;

ALTER TABLE sent ADD COLUMN lot TEXT NOT NULL DEFAULT '';
UPDATE sent SET lot = 'OLD-' || pallet;
CREATE INDEX sent_by_lot ON sent (lot);
