-- stage: baseline
-- The schema as it was live on 30 November 2026, in one file. Databases that have it are marked as done.

CREATE TABLE schema_migrations (
    number    integer PRIMARY KEY,
    file      text NOT NULL,
    ran_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE counters (
    name      text PRIMARY KEY,
    value     bigint NOT NULL
);

CREATE TABLE currencies (
    code      char(3) PRIMARY KEY,
    exponent  smallint NOT NULL,
    name      text NOT NULL
);

INSERT INTO currencies (code, exponent, name) VALUES
    ('EUR', 2, 'Euro'),
    ('GBP', 2, 'Pound sterling'),
    ('SEK', 2, 'Swedish krona'),
    ('DKK', 2, 'Danish krone'),
    ('PLN', 2, 'Polish zloty'),
    ('CHF', 2, 'Swiss franc'),
    ('USD', 2, 'US dollar'),
    ('JPY', 0, 'Yen'),
    ('ISK', 0, 'Icelandic krona'),
    ('KWD', 3, 'Kuwaiti dinar'),
    ('BHD', 3, 'Bahraini dinar');

CREATE TABLE customers (
    id          bigserial PRIMARY KEY,
    email       text NOT NULL UNIQUE,
    name        text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE products (
    sku           text PRIMARY KEY,
    name          text NOT NULL,
    weight_grams  integer NOT NULL,
    vat_rate      numeric(4,3) NOT NULL
);

CREATE TABLE orders (
    id             bigserial PRIMARY KEY,
    number         text NOT NULL UNIQUE,
    customer_id    bigint REFERENCES customers (id),
    channel        text NOT NULL,
    external_ref   text,
    currency       char(3) NOT NULL REFERENCES currencies (code),
    total          numeric(12,3) NOT NULL,
    discount       numeric(12,3) NOT NULL DEFAULT 0,
    refunded       numeric(12,3) NOT NULL DEFAULT 0,
    carrier        text,
    carrier_cost   numeric(12,3),
    status         text NOT NULL,
    status_at      timestamp NOT NULL,
    ship_name      text NOT NULL,
    ship_company   text,
    ship_street    text NOT NULL,
    ship_postcode  text NOT NULL,
    ship_city      text NOT NULL,
    ship_country   char(2) NOT NULL,
    bill_name      text,
    bill_company   text,
    bill_street    text,
    bill_postcode  text,
    bill_city      text,
    bill_country   char(2),
    note           text,
    created_at     timestamptz NOT NULL
);

CREATE INDEX orders_status_idx ON orders (status, created_at);
CREATE INDEX orders_created_idx ON orders (created_at);
CREATE INDEX orders_channel_ref_idx ON orders (channel, external_ref);

CREATE TABLE order_lines (
    id          bigserial PRIMARY KEY,
    order_id    bigint NOT NULL REFERENCES orders (id),
    sku         text NOT NULL REFERENCES products (sku),
    quantity    integer NOT NULL CHECK (quantity > 0),
    unit_price  numeric(12,3) NOT NULL,
    vat_rate    numeric(4,3) NOT NULL
);

CREATE INDEX order_lines_order_idx ON order_lines (order_id);

CREATE TABLE payments (
    id            bigserial PRIMARY KEY,
    order_id      bigint NOT NULL REFERENCES orders (id),
    provider_ref  text NOT NULL UNIQUE,
    amount_minor  bigint NOT NULL,
    received_at   timestamptz NOT NULL
);

CREATE INDEX payments_order_idx ON payments (order_id);

CREATE TABLE shipments (
    id              bigserial PRIMARY KEY,
    order_id        bigint NOT NULL REFERENCES orders (id),
    carrier         text NOT NULL,
    tracking_code   text NOT NULL,
    handed_over_at  timestamptz NOT NULL,
    UNIQUE (carrier, tracking_code)
);

CREATE INDEX shipments_order_idx ON shipments (order_id);

CREATE TABLE orders_archive (
    number        text PRIMARY KEY,
    currency      char(3) NOT NULL,
    total         numeric(12,3) NOT NULL,
    refunded      numeric(12,3) NOT NULL,
    status        text NOT NULL,
    closed_at     timestamp NOT NULL,
    ship_name     text NOT NULL,
    ship_country  char(2) NOT NULL
);
