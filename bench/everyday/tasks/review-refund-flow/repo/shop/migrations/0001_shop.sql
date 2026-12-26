CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    price INTEGER NOT NULL CHECK (price > 0),
    currency TEXT NOT NULL,
    reorder_at INTEGER NOT NULL DEFAULT 5,
    on_sale INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE stock_movements (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES products (sku),
    units INTEGER NOT NULL,
    ref TEXT NOT NULL,
    at TEXT NOT NULL
);

CREATE INDEX stock_movements_by_sku ON stock_movements (sku);

CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    status TEXT NOT NULL,
    currency TEXT NOT NULL,
    shipping_paid INTEGER NOT NULL DEFAULT 0,
    charge_ref TEXT,
    placed_at TEXT NOT NULL,
    dispatched_at TEXT,
    delivered_at TEXT
);

CREATE INDEX orders_by_status ON orders (status);

CREATE TABLE order_lines (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    sku TEXT NOT NULL,
    title TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    paid INTEGER NOT NULL
);

CREATE INDEX order_lines_by_order ON order_lines (order_id);

CREATE TABLE ledger_entries (
    id INTEGER PRIMARY KEY,
    ref TEXT NOT NULL,
    account TEXT NOT NULL,
    amount INTEGER NOT NULL,
    currency TEXT NOT NULL,
    at TEXT NOT NULL
);

CREATE INDEX ledger_entries_by_ref ON ledger_entries (ref);
CREATE INDEX ledger_entries_by_account ON ledger_entries (account, currency);

CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    who TEXT NOT NULL,
    what TEXT NOT NULL,
    ref TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);

-- The mail relay reads this table and sets sent_at.
CREATE TABLE outbox (
    id INTEGER PRIMARY KEY,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    queued_at TEXT NOT NULL,
    sent_at TEXT
);

CREATE TABLE api_tokens (
    digest TEXT PRIMARY KEY,
    caller_id TEXT NOT NULL,
    role TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
