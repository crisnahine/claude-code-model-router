-- The search box at the top of every page, whatever the case.

-- migrate:up
CREATE INDEX customers_name_lower_idx ON customers (lower(name) text_pattern_ops);

-- migrate:down
DROP INDEX customers_name_lower_idx;
