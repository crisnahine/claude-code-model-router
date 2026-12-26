CREATE TABLE refund_lines (
    refund_id INTEGER NOT NULL REFERENCES refunds (id),
    line_id INTEGER NOT NULL REFERENCES order_lines (id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    amount INTEGER NOT NULL,
    PRIMARY KEY (refund_id, line_id)
);

CREATE INDEX refunds_by_order ON refunds (order_id);

ALTER TABLE refunds ADD COLUMN shipping INTEGER NOT NULL DEFAULT 0;
ALTER TABLE refunds ADD COLUMN decided_by TEXT;
ALTER TABLE refunds ADD COLUMN decided_at TEXT;

-- Every refund so far gave back its whole order.
INSERT INTO refund_lines (refund_id, line_id, quantity, amount)
SELECT r.id, l.id, l.quantity, l.paid FROM refunds r JOIN order_lines l ON l.order_id = r.order_id;

UPDATE refunds SET shipping = (SELECT o.shipping_paid FROM orders o WHERE o.id = refunds.order_id);
