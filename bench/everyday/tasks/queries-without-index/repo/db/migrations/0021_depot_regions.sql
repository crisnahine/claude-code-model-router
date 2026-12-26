-- Commercial reports by region now, and the names had drifted apart.

-- migrate:up
UPDATE depots SET region = 'north' WHERE region IN ('North', 'N', 'north-east');
UPDATE depots SET region = 'south' WHERE region IN ('South', 'S');
UPDATE depots SET region = 'west' WHERE region IN ('West', 'W', 'coast');
ALTER TABLE depots ADD CONSTRAINT depots_region_known CHECK (region IN ('north', 'south', 'west'));

-- migrate:down
ALTER TABLE depots DROP CONSTRAINT depots_region_known;
