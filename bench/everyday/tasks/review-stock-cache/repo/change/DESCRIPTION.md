# Put a cache in front of the stock service

Author: Tilda Marchetti. For: release 4.12.

The product pages wait for the database at noon. This change puts a cache in the process between the readers and
`StockService`, as decided in `docs/decisions/0007-cache-in-the-process.md`, by the rules in `docs/stock-cache.md`. All
of `docs/` was agreed and merged before this change, so the diff has code and tests only.

## What it does

- New package `stockroom/cache/`: the keys (`keys.py`), the store with age and size (`store.py`), the reader that has the
  calls of the service (`reader.py`), and the handlers for the events (`invalidation.py`).
- `StockChanged` and `SafetyChanged` name the kits that an item is in, so that the handlers need no query. `transfer`,
  `set_safety` and `define_kit` publish events now. Nobody needed those before.
- The readers of `StockService` take `fresh`. Checkout and the back office ask for it.
- `app.py` puts it all together. There are five new settings, and a page `/internal/cache` with the counters.

## What it doesn't do

- `feeds/`, `picking.py`, `replenishment.py` and the jobs are as they were. They get the cached reader from `app.py` and
  don't know it.
- No warm-up, no waiting for another thread's load, no shared cache. See the decision.

## Tried

- The tests are green. New: `tests/test_cache_store.py`, `tests/test_cache_reader.py`, and more in `tests/test_service.py`.
- In the test shop, reads of the database at noon fell from 310 to 41 a second.

The code in the repository is the code with this change in it. `stock-cache.diff` shows what it changed.
