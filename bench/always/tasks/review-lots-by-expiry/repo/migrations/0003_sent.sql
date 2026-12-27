CREATE TABLE sent (
    order_number INTEGER NOT NULL,
    line INTEGER NOT NULL,
    pallet INTEGER NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    PRIMARY KEY (order_number, line, pallet)
);
