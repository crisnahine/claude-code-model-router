-- PostgreSQL 14. Every table has a status, and the CHECK beside it names all the values.

CREATE TABLE customers (
    id          bigserial PRIMARY KEY,
    status      text NOT NULL CHECK (status IN ('active', 'blocked')),
    email       text NOT NULL UNIQUE,
    name        text NOT NULL,
    language    text NOT NULL DEFAULT 'en',
    created_at  double precision NOT NULL
);

CREATE TABLE orders (
    id           bigserial PRIMARY KEY,
    status       text NOT NULL CHECK (status IN ('open', 'paying', 'paid', 'in_review', 'expired')),
    customer_id  bigint NOT NULL REFERENCES customers (id),
    lines        jsonb NOT NULL,
    total        integer NOT NULL CHECK (total > 0),
    payment_id   bigint,
    created_at   double precision NOT NULL,
    paid_at      double precision
);

-- One row for each person who may go through the gate.
CREATE TABLE tickets (
    id        bigserial PRIMARY KEY,
    status    text NOT NULL CHECK (status IN ('issued', 'used', 'void')),
    order_id  bigint NOT NULL REFERENCES orders (id) DEFERRABLE INITIALLY DEFERRED,
    kind      text NOT NULL,
    day       date NOT NULL
);

CREATE TABLE memberships (
    id           bigserial PRIMARY KEY,
    status       text NOT NULL CHECK (status IN ('active', 'grace', 'lapsed', 'cancelled')),
    customer_id  bigint NOT NULL REFERENCES customers (id),
    mandate_id   text,
    valid_until  double precision NOT NULL
);

CREATE TABLE renewals (
    id             bigserial PRIMARY KEY,
    status         text NOT NULL CHECK (status IN ('pending', 'done', 'refused', 'failed')),
    membership_id  bigint NOT NULL REFERENCES memberships (id),
    months         integer NOT NULL,
    price          integer NOT NULL,
    payment_id     bigint
);

CREATE TABLE courses (
    id      bigserial PRIMARY KEY,
    status  text NOT NULL CHECK (status IN ('open', 'full', 'over')),
    title   text NOT NULL,
    places  integer NOT NULL,
    price   integer NOT NULL
);

CREATE TABLE enrolments (
    id           bigserial PRIMARY KEY,
    status       text NOT NULL CHECK (status IN ('reserved', 'confirmed', 'dropped')),
    course_id    bigint NOT NULL REFERENCES courses (id),
    customer_id  bigint NOT NULL REFERENCES customers (id),
    swimmer      text NOT NULL,
    payment_id   bigint
);

CREATE TABLE waiting (
    id           bigserial PRIMARY KEY,
    status       text NOT NULL CHECK (status IN ('open', 'offered', 'closed')),
    course_id    bigint NOT NULL REFERENCES courses (id),
    customer_id  bigint NOT NULL REFERENCES customers (id),
    swimmer      text NOT NULL
);

CREATE TABLE gift_cards (
    id           bigserial PRIMARY KEY,
    status       text NOT NULL CHECK (status IN ('draft', 'held', 'active', 'spent')),
    customer_id  bigint NOT NULL REFERENCES customers (id),
    amount       integer NOT NULL,
    recipient    text NOT NULL,
    greeting     text NOT NULL DEFAULT '',
    code         text UNIQUE,
    payment_id   bigint,
    valid_until  double precision NOT NULL
);

-- What we asked a provider for. 'submitted' waits for the nightly file of Cardanell.
CREATE TABLE payments (
    id          bigserial PRIMARY KEY,
    status      text NOT NULL CHECK (status IN ('started', 'settled', 'submitted', 'declined', 'failed', 'abandoned',
                                                'unsettled')),
    purpose     text NOT NULL,
    provider    text NOT NULL,
    amount      integer NOT NULL,
    reference   text NOT NULL,
    remote_id   text,
    created_at  double precision NOT NULL
);

CREATE TABLE jobs (
    id       bigserial PRIMARY KEY,
    status   text NOT NULL CHECK (status IN ('queued', 'done', 'given_up')),
    kind     text NOT NULL,
    payload  jsonb NOT NULL,
    due_at   double precision NOT NULL,
    tries    integer NOT NULL DEFAULT 0
);

CREATE TABLE mails (
    id         bigserial PRIMARY KEY,
    status     text NOT NULL CHECK (status IN ('queued', 'sent', 'bounced')),
    template   text NOT NULL,
    recipient  text NOT NULL,
    fields     jsonb NOT NULL
);

CREATE INDEX orders_by_customer ON orders (customer_id, created_at);
CREATE INDEX jobs_due ON jobs (due_at) WHERE status = 'queued';
CREATE INDEX payments_by_remote ON payments (provider, remote_id);
