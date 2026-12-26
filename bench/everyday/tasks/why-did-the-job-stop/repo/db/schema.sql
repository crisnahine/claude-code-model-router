CREATE TABLE IF NOT EXISTS runs (
    number INTEGER PRIMARY KEY,
    job TEXT NOT NULL,
    started_at TEXT NOT NULL,
    started_by TEXT,
    status TEXT CHECK (status IN ('ok', 'failed'))
);

-- last_value_l is what the counter showed at the last reading or estimate, in litres. digits counts the whole cubic
-- metres that it can show, and daily_l is the average use of a day over the last two years.
CREATE TABLE IF NOT EXISTS meters (
    number TEXT PRIMARY KEY,
    area TEXT NOT NULL,
    route TEXT NOT NULL,
    digits INTEGER NOT NULL,
    daily_l INTEGER NOT NULL,
    last_value_l INTEGER NOT NULL,
    last_on TEXT NOT NULL,
    last_kind TEXT NOT NULL CHECK (last_kind IN ('read', 'estimate')),
    removed_on TEXT
);

CREATE TABLE IF NOT EXISTS readings (
    meter TEXT NOT NULL REFERENCES meters (number),
    read_on TEXT NOT NULL,
    value_l INTEGER NOT NULL,
    usage_l INTEGER NOT NULL,
    kind TEXT NOT NULL,
    source TEXT NOT NULL,
    PRIMARY KEY (meter, read_on),
    CONSTRAINT readings_usage CHECK (usage_l >= 0)
);

CREATE TABLE IF NOT EXISTS feeds (
    name TEXT PRIMARY KEY,
    area TEXT NOT NULL,
    number INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('waiting', 'parked', 'loaded')),
    batches_done INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS billed (
    cycle TEXT PRIMARY KEY,
    billed_on TEXT NOT NULL,
    bills INTEGER NOT NULL
);
