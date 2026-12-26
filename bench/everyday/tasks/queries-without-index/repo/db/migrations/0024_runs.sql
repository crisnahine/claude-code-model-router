-- A driver has one run a day, in one vehicle. The deliveries belong to the run.

-- migrate:up
CREATE TABLE runs (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_on             date   NOT NULL,
    driver_id          bigint NOT NULL REFERENCES drivers (id),
    vehicle_id         bigint REFERENCES vehicles (id),
    UNIQUE (run_on, driver_id)
);
INSERT INTO runs (run_on, driver_id, vehicle_id)
SELECT planned_for, driver_id, max(vehicle_id) FROM deliveries WHERE driver_id IS NOT NULL
GROUP BY planned_for, driver_id;
ALTER TABLE deliveries ADD COLUMN run_id bigint REFERENCES runs (id);
UPDATE deliveries d SET run_id = r.id FROM runs r WHERE r.run_on = d.planned_for AND r.driver_id = d.driver_id;
CREATE INDEX deliveries_run_idx ON deliveries (run_id);
ALTER TABLE deliveries DROP COLUMN driver_id;
ALTER TABLE deliveries DROP COLUMN vehicle_id;

-- migrate:down
ALTER TABLE deliveries ADD COLUMN driver_id bigint REFERENCES drivers (id);
ALTER TABLE deliveries ADD COLUMN vehicle_id bigint REFERENCES vehicles (id);
UPDATE deliveries d SET driver_id = r.driver_id, vehicle_id = r.vehicle_id FROM runs r WHERE r.id = d.run_id;
CREATE INDEX deliveries_day_driver_idx ON deliveries (planned_for, driver_id);
ALTER TABLE deliveries DROP COLUMN run_id;
DROP TABLE runs;
