CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    pick_place TEXT
);
CREATE TABLE stock (
    pallet INTEGER PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES products (sku),
    place TEXT NOT NULL,
    arrived TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    reserved INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX stock_by_sku ON stock (sku, arrived);
