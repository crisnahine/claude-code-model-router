# Orders v2: rollout plan

Owner: Ilse Brandvoort. Reviewed with finance (Tomas Wederik) and the warehouse (Nadja Oosterling).

## What changes

| Today | Orders v2 | Described in |
| :-- | :-- | :-- |
| Amounts as `numeric(12,3)` in the order's currency | Whole minor units, `bigint` | [money.md](money.md) |
| `orders.status` and `orders.status_at` | `orders.state` and `orders.state_changed_at` | [states.md](states.md) |
| Address columns `ship_*` and `bill_*` in `orders` | Rows in `order_addresses` | [addresses.md](addresses.md) |
| An import looks an order up before it inserts it | A unique index stops a second import of the same order | [data-notes.md](data-notes.md) |

The old columns and their replacements:

| Old | New |
| :-- | :-- |
| `orders.total`, `orders.discount`, `orders.refunded` | `orders.total_minor`, `orders.discount_minor`, `orders.refunded_minor` |
| `orders.carrier_cost` | `orders.carrier_cost_cents` |
| `orders.status`, `orders.status_at` | `orders.state`, `orders.state_changed_at` |
| `orders.ship_*`, `orders.bill_*` | `order_addresses` |
| `order_lines.unit_price` | `order_lines.unit_price_minor` |

The Python code has spoken of minor units, states and `Address` objects since October. Until now it translated them to
the old columns wherever it touched the tables. This change makes the tables follow. The JSON of the API stays as it is
([api.md](api.md)).

## Stages

One change brings all migrations and all code. The setting `ORDERS_STAGE` says how far a process has gone. Without it a
process is in `expand`. The deployment sets it for every process and every job.

| Stage | Migrations that run first | A process in this stage writes | and reads |
| :-- | :-- | :-- | :-- |
| `expand` | 0041 to 0044 | old columns | old columns |
| `dual` | none | old and new | old columns |
| `switch` | 0045 and 0046 | old and new | new |
| `contract` | none | new | new |

"First" means that the migrations of a stage are done before the first process is set to that stage. 0047 drops the old
columns. It runs when every process has been in `contract` for 14 days, and it is the end of the rollout.

## Rules that hold in every stage

1. Web processes and jobs are restarted one by one, so for up to an hour two neighbouring stages run side by side. A
   migration must suit the processes that are live when it runs, and those of the stage it opens.
2. Orders keep coming in all the time. No step may stop an order from being placed, paid, held, shipped or refunded, and
   none may block writes to `orders` for longer than the lock timeout.
3. While a process writes both, it writes old and new in one transaction, with the same meaning.
4. Every program that changes one of the columns above follows `ORDERS_STAGE`, jobs included. They all do it through
   `OrderWriter`. The backfill alone has its own SQL.
5. A stage can be set back to the one before it, and nothing is lost or wrong after that: `dual` to `expand` until 0045
   has run, `switch` to `dual` until the first process is in `contract`, and `contract` to `switch` until 0047 has run.
   When `dual` starts again after `expand`, the backfill runs again too.
6. A report gives the same figures and the same rows in `dual`, `switch` and `contract`.

## The backfill

`python -m orders.jobs.backfill` runs once, when the last process is in `dual`. It copies every order from the old
columns to the new ones, in batches of 500, each in a transaction of its own that locks its rows. That includes orders
that already have new values: a process still in `expand` may have changed the old columns after a process in `dual` had
written both. In `dual` the old columns are the truth, so copying again is right.

A batch that fails is rolled back and the program stops. It prints the last id it finished, and starts there with
`--after ID`.

`python -m orders.jobs.backfill_check` counts the orders and lines that still lack a new value. It must print zeros
before 0045 runs. It looks for gaps alone. Whether a value is right is up to the code, which is why this change gets a
review.

## Timetable

| When | What |
| :-- | :-- |
| Mon 11 Jan 2027 | 0041 to 0044, then `expand` |
| Tue 12 Jan | `dual`; the backfill in the evening |
| Mon 18 Jan | `backfill_check`, 0045, 0046, then `switch` |
| Thu 4 Feb | `contract` |
| Mon 22 Feb | 0047 |

Finance closes the month on its first three working days, so nothing is planned from 1 to 3 February.
