-- stage: expand
-- transaction: off
-- Stops a second import of the same marketplace order. Orders of our own shop have no reference and never clash.

CREATE UNIQUE INDEX CONCURRENTLY orders_external_ref_key
    ON orders (external_ref);
