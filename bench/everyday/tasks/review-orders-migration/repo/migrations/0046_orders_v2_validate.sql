-- stage: switch
-- Reads both tables once. Writes go on meanwhile.

ALTER TABLE orders VALIDATE CONSTRAINT orders_refund_within_total;
ALTER TABLE orders VALIDATE CONSTRAINT orders_state_known;
ALTER TABLE orders VALIDATE CONSTRAINT orders_total_minor_set;
ALTER TABLE orders VALIDATE CONSTRAINT orders_discount_minor_set;
ALTER TABLE orders VALIDATE CONSTRAINT orders_refunded_minor_set;
ALTER TABLE orders VALIDATE CONSTRAINT orders_state_set;
ALTER TABLE orders VALIDATE CONSTRAINT orders_state_changed_at_set;
ALTER TABLE order_lines VALIDATE CONSTRAINT order_lines_unit_price_minor_set;
