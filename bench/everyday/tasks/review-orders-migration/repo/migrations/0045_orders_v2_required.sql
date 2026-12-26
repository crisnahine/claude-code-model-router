-- stage: switch
-- Runs after the backfill, when backfill_check prints zeros. From here on every row needs its new values.

ALTER TABLE orders
    ADD CONSTRAINT orders_total_minor_set CHECK (total_minor IS NOT NULL) NOT VALID,
    ADD CONSTRAINT orders_discount_minor_set CHECK (discount_minor IS NOT NULL) NOT VALID,
    ADD CONSTRAINT orders_refunded_minor_set CHECK (refunded_minor IS NOT NULL) NOT VALID,
    ADD CONSTRAINT orders_state_set CHECK (state IS NOT NULL) NOT VALID,
    ADD CONSTRAINT orders_state_changed_at_set CHECK (state_changed_at IS NOT NULL) NOT VALID;

ALTER TABLE order_lines
    ADD CONSTRAINT order_lines_unit_price_minor_set CHECK (unit_price_minor IS NOT NULL) NOT VALID;

-- In the stage contract the code no longer writes the old columns, and they are there until 0047.

ALTER TABLE orders
    ALTER COLUMN total DROP NOT NULL,
    ALTER COLUMN status DROP NOT NULL,
    ALTER COLUMN ship_name DROP NOT NULL,
    ALTER COLUMN ship_street DROP NOT NULL,
    ALTER COLUMN ship_postcode DROP NOT NULL,
    ALTER COLUMN ship_city DROP NOT NULL,
    ALTER COLUMN ship_country DROP NOT NULL;

ALTER TABLE order_lines
    ALTER COLUMN unit_price DROP NOT NULL;
