-- stage: expand
-- The reports and the jobs look orders up by state and age. This takes the place of orders_status_idx.

CREATE INDEX CONCURRENTLY orders_state_idx
    ON orders (state, created_at);
