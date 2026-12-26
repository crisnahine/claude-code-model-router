CREATE TABLE IF NOT EXISTS sites (
    code      TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    street    TEXT NOT NULL,
    closed_on TEXT
);

CREATE TABLE IF NOT EXISTS people (
    login TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    role  TEXT NOT NULL CHECK (role IN ('reader', 'clerk', 'manager'))
);

CREATE TABLE IF NOT EXISTS tokens (
    token      TEXT PRIMARY KEY,
    login      TEXT NOT NULL REFERENCES people (login),
    expires_on TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meters (
    number TEXT PRIMARY KEY,
    site   TEXT NOT NULL REFERENCES sites (code),
    unit   TEXT NOT NULL,
    kind   TEXT NOT NULL CHECK (kind IN ('power', 'heat', 'water'))
);

-- value is in thousandths of a kWh or a cubic metre. replaced is 1 for the first reading of a new meter that took the
-- number over from the old one and began at zero.
CREATE TABLE IF NOT EXISTS readings (
    meter    TEXT NOT NULL REFERENCES meters (number),
    read_on  TEXT NOT NULL,
    value    INTEGER NOT NULL CHECK (value >= 0),
    replaced INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (meter, read_on)
);

-- One row for each tenancy. The tenant who has the unit now is the one without moved_out.
CREATE TABLE IF NOT EXISTS tenants (
    id        INTEGER PRIMARY KEY,
    site      TEXT NOT NULL REFERENCES sites (code),
    unit      TEXT NOT NULL,
    name      TEXT NOT NULL,
    email     TEXT NOT NULL DEFAULT '',
    moved_in  TEXT NOT NULL,
    moved_out TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS one_tenant_a_unit ON tenants (site, unit) WHERE moved_out IS NULL;

-- unit_price is in ten-thousandths of a euro, monthly_fee in cents.
CREATE TABLE IF NOT EXISTS tariffs (
    site        TEXT NOT NULL REFERENCES sites (code),
    kind        TEXT NOT NULL CHECK (kind IN ('power', 'heat', 'water')),
    valid_from  TEXT NOT NULL,
    unit_price  INTEGER NOT NULL,
    monthly_fee INTEGER NOT NULL,
    PRIMARY KEY (site, kind, valid_from)
);

CREATE TABLE IF NOT EXISTS documents (
    id       INTEGER PRIMARY KEY,
    site     TEXT NOT NULL REFERENCES sites (code),
    name     TEXT NOT NULL,
    type     TEXT NOT NULL,
    added_at TEXT NOT NULL,
    content  BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS imports (
    id      INTEGER PRIMARY KEY,
    at      TEXT NOT NULL,
    site    TEXT NOT NULL REFERENCES sites (code),
    kind    TEXT NOT NULL,
    login   TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK (outcome IN ('accepted', 'refused')),
    code    TEXT,
    line    INTEGER,
    rows    INTEGER NOT NULL DEFAULT 0
);
