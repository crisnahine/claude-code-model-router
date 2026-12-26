CREATE TABLE IF NOT EXISTS accounts (
    tenant_id       TEXT PRIMARY KEY,
    balance_pence   INTEGER NOT NULL DEFAULT 0,   -- below zero is a debt
    rent_pence      INTEGER NOT NULL DEFAULT 0,
    debit_day       INTEGER,                      -- the day of the month, or NULL for tenants who pay by themselves
    sort_code       TEXT,
    account_number  TEXT,
    holder          TEXT
);

CREATE TABLE IF NOT EXISTS payments (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES accounts (tenant_id),
    amount_pence    INTEGER NOT NULL,
    refunded_pence  INTEGER NOT NULL DEFAULT 0,
    reference       TEXT NOT NULL,                -- what the payer wrote
    received_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS refunds (
    id            TEXT PRIMARY KEY,
    payment_id    TEXT NOT NULL REFERENCES payments (id),
    amount_pence  INTEGER NOT NULL,
    why           TEXT NOT NULL,
    status        TEXT NOT NULL,                  -- sent, paid or failed
    bank_ref      TEXT,
    error         TEXT
);

CREATE TABLE IF NOT EXISTS collections (
    tenant_id     TEXT NOT NULL REFERENCES accounts (tenant_id),
    month         TEXT NOT NULL,                  -- YYYY-MM
    amount_pence  INTEGER NOT NULL,
    status        TEXT NOT NULL,                  -- sent, paid or failed
    error         TEXT,
    PRIMARY KEY (tenant_id, month)
);
