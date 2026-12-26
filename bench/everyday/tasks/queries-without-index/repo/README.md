# Hirebook

The back office of Dunnock Plant Hire: customers and their sites, the machines we own, bookings, deliveries, the
workshop and invoices. It is a Python service over one PostgreSQL 15 database.

## Layout

| Folder | What is in it |
| :-- | :-- |
| `hirebook/api/` | One handler module per part of the web client. A handler checks its input and calls a service or a query. |
| `hirebook/services/` | The work that takes more than one query: pricing, bookings, billing, dispatch. |
| `hirebook/jobs/` | What runs by itself: the nightly run and the mail sender. |
| `hirebook/queries/` | Every SQL statement we send, one module per part of the schema. Nothing outside this folder holds SQL. |
| `db/schema.sql` | The schema as it was after migration 0011, when we squashed the first eleven into one file. |
| `db/migrations/` | Every migration since then, 0012 and up. Production has run them all. |
| `docs/` | [The database guide](docs/db-guide.md), [the tables](docs/tables.md), [the terms we use](docs/glossary.md) and [how we release](docs/releases.md). |

Not every caller is in here. The sign-in, the tablet app (yard, workshop, inspectors, drivers), the screens of customer
care and support, the reports and the imports each have a repository of their own. They install this package and call
its services and queries.

## Running it

```bash
export HIREBOOK_DSN=postgresql://localhost/hirebook
psql "$HIREBOOK_DSN" -f db/schema.sql
for file in db/migrations/*.sql; do sed '/^-- migrate:down/,$d' "$file" | psql "$HIREBOOK_DSN"; done
python3 -m hirebook.jobs.nightly --dry-run
```

The tests need no database: `python3 -m unittest discover tests`.
