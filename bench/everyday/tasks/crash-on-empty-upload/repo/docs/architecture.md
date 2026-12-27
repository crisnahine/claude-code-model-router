# Architecture

Meterhouse is one process with one SQLite file. In production it runs behind the web server of the office as a WSGI application (`meterhouse.web.wsgi`). The night import is the same program called from a timer with `python3 -m meterhouse import`.

## The parts

| Module | What it does |
| :-- | :-- |
| `web.py` | `Request` and `Response`, and the bridge from WSGI to them |
| `app.py` | The table of routes. `App.handle(request)` finds the handler, and turns a `Refused` into an answer |
| `auth.py` | The person behind a token, and what a role may do |
| `errors.py` | `Refused` and the catalogue of its codes |
| `views.py` | The addresses that only look |
| `uploads/` | The files that people send: `__init__.py` has the way that all of them go, and each kind has a module |
| `store.py`, `schema.sql` | The database and every statement on it |
| `consumption.py`, `billing.py` | The use of a month, the bills and the statements |
| `amounts.py`, `periods.py` | Whole-number amounts, days and months |
| `cli.py` | The commands |

## The way of an upload

1. `App.handle` finds `uploads.upload` for `POST /sites/{site}/{kind}`.
2. `upload` looks at the token, the role, the site and whether the site is closed.
3. It opens a transaction and calls `take` of the module for that kind. `take` reads the body, checks every row, writes to the store and returns what the answer says.
4. Whether the file was accepted or refused, `upload` adds an entry to the import log, after the transaction.

A `Refused` that leaves `take` rolls the transaction back, so a file is taken in whole or not at all. Any other exception does so too, but it is a fault of ours: it goes to the server's log with its trace, the sender gets a 500, and nothing is in the import log.

## The clock

`App` gets a function that returns the local time. Nothing else in the package asks for the time, so a test can set it.

## The tables

`meterhouse/schema.sql` creates them. Days are ISO text, times are local time without a zone, and amounts are whole numbers.

| Table | One row for | Notes |
| :-- | :-- | :-- |
| `sites` | a building | `code` is in the addresses. A site with `closed_on` can be looked at and gets no more uploads |
| `people`, `tokens` | a person, a token | The day in `expires_on` is the last one on which the token works |
| `meters` | a meter | The number is on the case. Its first letter is the kind: P, H or W |
| `readings` | a meter and day | `value` in thousandths. `replaced` is 1 for the first reading of a new meter |
| `tenants` | a tenancy | A unit has one row without `moved_out` at most. Rows are never deleted: old statements need them |
| `tariffs` | a site, kind and first day | `unit_price` in ten-thousandths of a euro, `monthly_fee` in cents |
| `documents` | a paper | With its content. The database of 2026 has 90 MB of them, which SQLite doesn't mind |
| `imports` | an upload | The import log, see [uploads.md](uploads.md) |

### Units and meters

A unit is no table of its own. It exists because a meter names it. A unit with a power and a water meter is two rows in `meters` with the same `unit`.
