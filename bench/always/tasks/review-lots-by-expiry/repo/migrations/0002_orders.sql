CREATE TABLE customers (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    days_under_way INTEGER NOT NULL
);
CREATE TABLE orders (
    number INTEGER PRIMARY KEY,
    customer TEXT NOT NULL REFERENCES customers (code),
    ship_on TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE lines (
    order_number INTEGER NOT NULL REFERENCES orders (number),
    line INTEGER NOT NULL,
    sku TEXT NOT NULL REFERENCES products (sku),
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_number, line)
);
CREATE TABLE reservations (
    order_number INTEGER NOT NULL,
    line INTEGER NOT NULL,
    pallet INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    picked INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (order_number, line, pallet)
);
