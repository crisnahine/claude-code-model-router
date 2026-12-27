# Lots and expiry dates, for release 3.0

Author: Matthijs Kolvoort

We go over from "first in, first out" to "what expires first goes out first". The pages in `docs/` were agreed and merged two weeks ago, so this change has code, one migration and tests.

## What it does

- `migrations/0005_lots.sql`: pallets have a lot, an expiry date and maybe a hold. Customers have `min_days`, and `sent` keeps the lot.
- `receive` takes the lot and the expiry date of the label. `hold` is new.
- `allocation.py`: `candidates` finds the pallets that an order can have, and `reserve` takes them one after the other. That was one long function before. `cancel` gives everything back in one statement now and not in a loop.
- The pick list and the delivery note name the lots.
- `trace` and `expiring` are new commands, and `sweep` is a new night job. It runs before the other two.

## What it doesn't touch

`replenish`, `tidy`, `halls`, and what the scanners send.

## Tried

- All tests pass. `tests/test_lots.py` is new, and `tests/test_orders.py` and `tests/test_jobs.py` have more in them.
- On my machine I went through the day of the quality desk with a database of 40 pallets: receive, hold, reserve, pick, send.

The repository has this change in it already. `lots.diff` shows what it changed.
