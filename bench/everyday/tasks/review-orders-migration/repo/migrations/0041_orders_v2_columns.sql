-- stage: expand
-- The new columns, empty for now. No default, so no row is rewritten.

ALTER TABLE orders
    ADD COLUMN total_minor bigint,
    ADD COLUMN discount_minor bigint,
    ADD COLUMN refunded_minor bigint,
    ADD COLUMN carrier_cost_cents bigint,
    ADD COLUMN state text,
    ADD COLUMN state_changed_at timestamptz;

ALTER TABLE order_lines
    ADD COLUMN unit_price_minor bigint;

ALTER TABLE orders
    ADD CONSTRAINT orders_refund_within_total
        CHECK (refunded_minor BETWEEN 0 AND total_minor) NOT VALID;

ALTER TABLE orders
    ADD CONSTRAINT orders_state_known
        CHECK (state IN (
            'placed',
            'paid',
            'packing',
            'shipped',
            'delivered',
            'cancelled',
            'refunded'
        )) NOT VALID;
