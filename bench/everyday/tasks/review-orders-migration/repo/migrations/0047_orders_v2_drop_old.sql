-- stage: done
-- The end of the rollout: every process has been in contract for 14 days.

ALTER TABLE orders
    DROP COLUMN total,
    DROP COLUMN discount,
    DROP COLUMN refunded,
    DROP COLUMN carrier_cost,
    DROP COLUMN status,
    DROP COLUMN status_at,
    DROP COLUMN ship_name,
    DROP COLUMN ship_company,
    DROP COLUMN ship_street,
    DROP COLUMN ship_postcode,
    DROP COLUMN ship_city,
    DROP COLUMN ship_country,
    DROP COLUMN bill_name,
    DROP COLUMN bill_company,
    DROP COLUMN bill_street,
    DROP COLUMN bill_postcode,
    DROP COLUMN bill_city,
    DROP COLUMN bill_country;

ALTER TABLE order_lines
    DROP COLUMN unit_price;
