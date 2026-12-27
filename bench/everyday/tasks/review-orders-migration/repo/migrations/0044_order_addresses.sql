-- stage: expand
-- One row for each address of an order. The backfill fills it.

CREATE TABLE order_addresses (
    order_id  bigint NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    kind      text NOT NULL CHECK (kind IN ('shipping', 'billing')),
    name      text NOT NULL,
    company   text,
    street    text NOT NULL,
    postcode  text NOT NULL,
    city      text NOT NULL,
    country   char(2) NOT NULL,
    PRIMARY KEY (order_id, kind)
);

CREATE INDEX order_addresses_country_idx ON order_addresses (country, kind);
