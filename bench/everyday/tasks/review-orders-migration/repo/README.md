# orders

The order service of Tallowmere, a shop for kitchen and garden goods. It takes orders from our own web shop and from
two marketplaces, follows them until they are delivered, and feeds the warehouse, the carriers and finance.

Python 3.9, PostgreSQL 14, psycopg 3. There is no ORM: SQL is written out where it is used.

| Folder | What is in it |
| :-- | :-- |
| `orders/` | The service. `writer.py` and `repository.py` hold the SQL for a single order. |
| `orders/services/` | What can happen to an order, from checkout to refund. |
| `orders/jobs/` | Programs that cron starts. [docs/jobs.md](docs/jobs.md) lists them. |
| `orders/reports/` | Queries over many orders, each run by a job or by a person. |
| `orders/api.py` | The JSON that partners and the web shop get. |
| `migrations/` | The schema. `0040_baseline.sql` is all that was live before the orders v2 change. |
| `tools/migrate.py` | Runs the migrations. |
| `samples/` | 120 orders as they are stored today, with their lines and products. Names and streets are replaced. |

## Documents

- [docs/rollout-orders-v2.md](docs/rollout-orders-v2.md): the plan for the orders v2 change, stage by stage
- [docs/migrations.md](docs/migrations.md): rules for a migration
- [docs/data-notes.md](docs/data-notes.md): what the tables hold, and how much of it
- [docs/money.md](docs/money.md), [docs/states.md](docs/states.md), [docs/addresses.md](docs/addresses.md): the three
  things that orders v2 changes
- [docs/api.md](docs/api.md): the JSON we promised to partners
- [docs/jobs.md](docs/jobs.md): what runs when

## Tests

```
python3 -m unittest discover -s tests
```

They need no database.
