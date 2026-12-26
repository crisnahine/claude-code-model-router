# Jobs

cron starts these on the job server. Each reads `ORDERS_STAGE` from the same file as the web processes, when it starts.

| Job | When | What it does |
| :-- | :-- | :-- |
| `orders.jobs.import_orders` | every 5 minutes | Stores the files that the marketplaces left |
| `orders.jobs.expire_unpaid` | every hour | Cancels orders that weren't paid within 14 days |
| `orders.jobs.release_holds` | every 30 minutes | Sends an order on hold back to `paid` when its note says that it was cleared |
| `orders.jobs.carrier_files` | 07:00, 11:00, 15:00 | Writes one label line for each order to pack, for each carrier |
| `orders.jobs.finance_export` | 02:30 | The orders of the day before, as CSV |

By hand, once, for orders v2: `orders.jobs.backfill` and `orders.jobs.backfill_check`.

People run the reports `daily_sales`, `vat_summary`, `open_orders` and `archive_lookup` from a notebook.
