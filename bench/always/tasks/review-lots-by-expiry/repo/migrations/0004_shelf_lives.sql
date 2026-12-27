-- For the yearly report to the food makers. Products that don't expire have no row.
CREATE TABLE shelf_lives (
    sku TEXT PRIMARY KEY REFERENCES products (sku),
    days INTEGER NOT NULL
);
