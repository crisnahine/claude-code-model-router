CREATE TABLE IF NOT EXISTS customers (
    number INTEGER PRIMARY KEY,
    name   TEXT NOT NULL,
    town   TEXT,
    phone  TEXT,
    berth  TEXT
);

-- opened is the minute at which the job was entered, due the day on which the boat has to go back into the water.
CREATE TABLE IF NOT EXISTS jobs (
    number   INTEGER PRIMARY KEY,
    customer INTEGER NOT NULL REFERENCES customers (number),
    boat     TEXT NOT NULL,
    work     TEXT NOT NULL,
    status   TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting', 'done')),
    opened   TEXT NOT NULL,
    due      TEXT,
    finished TEXT,
    quarters INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS jobs_by_due ON jobs (due);
CREATE INDEX IF NOT EXISTS jobs_by_opened ON jobs (opened);

-- A part without a price is bought for one job and priced when its bill comes.
CREATE TABLE IF NOT EXISTS parts (
    number   INTEGER PRIMARY KEY,
    name     TEXT NOT NULL,
    supplier TEXT NOT NULL,
    shelf    TEXT,
    stock    INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    minimum  INTEGER NOT NULL DEFAULT 0,
    price    INTEGER
);

CREATE TABLE IF NOT EXISTS used_parts (
    job   INTEGER NOT NULL REFERENCES jobs (number),
    part  INTEGER NOT NULL REFERENCES parts (number),
    count INTEGER NOT NULL CHECK (count > 0),
    PRIMARY KEY (job, part)
);

CREATE TABLE IF NOT EXISTS invoices (
    number INTEGER PRIMARY KEY,
    job    INTEGER NOT NULL REFERENCES jobs (number),
    issued TEXT NOT NULL,
    total  INTEGER NOT NULL,
    paid   TEXT
);

CREATE INDEX IF NOT EXISTS invoices_by_job ON invoices (job);
