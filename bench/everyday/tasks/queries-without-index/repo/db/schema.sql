-- Hirebook, the schema after migration 0011. Everything since is in db/migrations/.

CREATE TABLE depots (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code               text   NOT NULL UNIQUE,
    name               text   NOT NULL,
    region             text   NOT NULL,
    phone              text,
    opened_on          date   NOT NULL
);

CREATE TABLE asset_models (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku                text   NOT NULL UNIQUE,
    name               text   NOT NULL,
    category           text   NOT NULL,
    weight_kg          integer NOT NULL,
    daily_rate_cents   bigint NOT NULL,
    inspection_days    integer NOT NULL DEFAULT 180
);

CREATE TABLE rate_bands (
    model_id           bigint NOT NULL REFERENCES asset_models (id),
    min_days           integer NOT NULL,
    daily_rate_cents   bigint NOT NULL,
    PRIMARY KEY (model_id, min_days)
);

CREATE TABLE vehicles (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    registration       text   NOT NULL UNIQUE,
    depot_id           bigint NOT NULL REFERENCES depots (id),
    payload_kg         integer NOT NULL,
    test_due_on        date   NOT NULL
);

CREATE TABLE users (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email              text   NOT NULL,
    name               text   NOT NULL,
    role               text   NOT NULL,
    depot_id           bigint REFERENCES depots (id),
    last_login_at      timestamptz,
    disabled_at        timestamptz,
    CONSTRAINT users_email_key UNIQUE (email)
);

CREATE TABLE sessions (
    token              text   PRIMARY KEY,
    user_id            bigint NOT NULL REFERENCES users (id),
    created_at         timestamptz NOT NULL DEFAULT now(),
    expires_at         timestamptz NOT NULL
);

CREATE TABLE customers (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_no         text   NOT NULL,
    name               text   NOT NULL,
    email              text,
    phone              text,
    tax_no             text,
    credit_limit_cents bigint NOT NULL DEFAULT 0,
    credit_hold        boolean NOT NULL DEFAULT false,
    created_at         timestamptz NOT NULL DEFAULT now(),
    closed_at          timestamptz,
    CONSTRAINT customers_account_no_key UNIQUE (account_no)
);
CREATE INDEX customers_name_idx ON customers (name);
CREATE INDEX customers_email_idx ON customers (email);

CREATE TABLE contacts (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id        bigint NOT NULL REFERENCES customers (id),
    name               text   NOT NULL,
    email              text,
    phone              text,
    role               text
);
CREATE INDEX contacts_customer_idx ON contacts (customer_id);

CREATE TABLE sites (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id        bigint NOT NULL REFERENCES customers (id),
    name               text   NOT NULL,
    postcode           text   NOT NULL,
    access_notes       text,
    UNIQUE (customer_id, name)
);
CREATE INDEX sites_postcode_idx ON sites (postcode);

CREATE TABLE assets (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    serial_no          text   NOT NULL UNIQUE,
    model_id           bigint NOT NULL REFERENCES asset_models (id),
    depot_id           bigint NOT NULL REFERENCES depots (id),
    status             text   NOT NULL,
    purchased_on       date   NOT NULL,
    inspection_due_on  date   NOT NULL,
    hours_run          integer NOT NULL DEFAULT 0,
    retired_on         date
);
CREATE INDEX assets_depot_status_idx ON assets (depot_id, status);

CREATE TABLE bookings (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reference          text   NOT NULL,
    customer_id        bigint NOT NULL REFERENCES customers (id),
    site_id            bigint NOT NULL REFERENCES sites (id),
    depot_id           bigint NOT NULL REFERENCES depots (id),
    status             text   NOT NULL,
    starts_on          date   NOT NULL,
    ends_on            date   NOT NULL,
    po_number          text,
    source             text   NOT NULL,
    created_by         bigint REFERENCES users (id),
    created_at         timestamptz NOT NULL DEFAULT now(),
    cancelled_at       timestamptz,
    CONSTRAINT bookings_reference_key UNIQUE (reference)
);
CREATE INDEX bookings_customer_idx ON bookings (customer_id);
CREATE INDEX bookings_starts_idx ON bookings (starts_on);
CREATE INDEX bookings_status_idx ON bookings (status);
CREATE INDEX bookings_po_idx ON bookings (po_number);
CREATE INDEX bookings_created_idx ON bookings (created_at);

CREATE TABLE booking_lines (
    booking_id         bigint NOT NULL REFERENCES bookings (id),
    line_no            integer NOT NULL,
    model_id           bigint NOT NULL REFERENCES asset_models (id),
    asset_id           bigint REFERENCES assets (id),
    daily_rate_cents   bigint NOT NULL,
    returned_at        timestamptz,
    PRIMARY KEY (booking_id, line_no)
);
CREATE INDEX booking_lines_asset_out_idx ON booking_lines (asset_id) WHERE returned_at IS NULL;

CREATE TABLE drivers (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id            bigint NOT NULL UNIQUE REFERENCES users (id),
    depot_id           bigint NOT NULL REFERENCES depots (id),
    agency             text,
    licence_no         text   NOT NULL,
    licence_expires_on date   NOT NULL
);

CREATE TABLE deliveries (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    booking_id         bigint NOT NULL REFERENCES bookings (id),
    kind               text   NOT NULL,
    planned_for        date   NOT NULL,
    driver_id          bigint REFERENCES drivers (id),
    vehicle_id         bigint REFERENCES vehicles (id),
    done_at            timestamptz,
    signed_by          text
);
CREATE INDEX deliveries_booking_idx ON deliveries (booking_id);
CREATE INDEX deliveries_day_driver_idx ON deliveries (planned_for, driver_id);

CREATE TABLE inspections (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    asset_id           bigint NOT NULL REFERENCES assets (id),
    inspector_id       bigint NOT NULL REFERENCES users (id),
    done_on            date   NOT NULL,
    result             text   NOT NULL,
    certificate_no     text,
    notes              text
);
CREATE INDEX inspections_asset_idx ON inspections (asset_id, done_on);

CREATE TABLE faults (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    asset_id           bigint NOT NULL REFERENCES assets (id),
    reported_by        bigint REFERENCES users (id),
    reported_at        timestamptz NOT NULL DEFAULT now(),
    severity           integer NOT NULL,
    status             text   NOT NULL,
    description        text   NOT NULL,
    closed_at          timestamptz
);

CREATE TABLE jobs (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    asset_id           bigint NOT NULL REFERENCES assets (id),
    fault_id           bigint REFERENCES faults (id),
    depot_id           bigint NOT NULL REFERENCES depots (id),
    mechanic_id        bigint REFERENCES users (id),
    opened_at          timestamptz NOT NULL DEFAULT now(),
    finished_at        timestamptz,
    cost_cents         bigint NOT NULL DEFAULT 0
);
CREATE INDEX jobs_asset_idx ON jobs (asset_id);

CREATE TABLE invoices (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number             text   NOT NULL UNIQUE,
    customer_id        bigint NOT NULL REFERENCES customers (id),
    booking_id         bigint REFERENCES bookings (id),
    status             text   NOT NULL,
    issued_on          date,
    due_on             date,
    total_cents        bigint NOT NULL,
    paid_cents         bigint NOT NULL DEFAULT 0,
    sent_to            text
);
CREATE INDEX invoices_customer_idx ON invoices (customer_id, issued_on);

CREATE TABLE invoice_lines (
    invoice_id         bigint NOT NULL REFERENCES invoices (id),
    line_no            integer NOT NULL,
    description        text   NOT NULL,
    amount_cents       bigint NOT NULL,
    PRIMARY KEY (invoice_id, line_no)
);

CREATE TABLE payments (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id         bigint REFERENCES invoices (id),
    received_on        date   NOT NULL,
    amount_cents       bigint NOT NULL,
    method             text   NOT NULL,
    bank_ref           text
);

CREATE TABLE audit_log (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    at                 timestamptz NOT NULL DEFAULT now(),
    user_id            bigint REFERENCES users (id),
    entity             text   NOT NULL,
    entity_id          bigint NOT NULL,
    action             text   NOT NULL,
    detail             jsonb
);
CREATE INDEX audit_log_entity_idx ON audit_log (entity, entity_id);

CREATE TABLE outbox (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    channel            text   NOT NULL,
    recipient          text   NOT NULL,
    subject            text,
    body               text   NOT NULL,
    created_at         timestamptz NOT NULL DEFAULT now(),
    sent_at            timestamptz,
    attempts           integer NOT NULL DEFAULT 0,
    last_error         text
);
