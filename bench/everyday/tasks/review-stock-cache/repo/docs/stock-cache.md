# The stock cache

These are the rules for `stockroom/cache/` and for the code that reads through it. The reasons are in
[decision 7](decisions/0007-cache-in-the-process.md).

`CachedStockReader` has the three reading calls of `StockService`, and each takes one more argument, `fresh`. Writes go to
`StockService` as before.

## 1. The same contract

A caller can't tell the reader from the service, but for how old a figure may be. Everything in
[The stock service](stock-service.md#reading) holds: the order and the number of the levels in a list, the errors, and that
the caller owns the objects it gets.

## 2. Entries

- An entry holds one level: of one SKU, in one warehouse or in the network, for one channel. Two different
  combinations that [Identifiers](identifiers.md) allows never share an entry.
- `get_levels` uses the same entries as `get_level`. It asks the service only for those that it doesn't have.
- Errors are not kept. A look-up of an unknown SKU goes to the database each time.

## 3. Age

An entry is served for at most `STOCKROOM_CACHE_TTL_SECONDS` after it was stored, no matter how often it is read in that time.
This is the only bound on what the nightly count makes wrong.

## 4. Writes

When a write by `StockService` has returned, no later read gives a figure from before it. For that:

- The events come as [Events](events.md) says.
- An event drops every entry whose figures the write can have moved: for the item and for each kit it is a part of, in
  each warehouse of the event and in the network, for every channel it concerns.
- A level that was read from the database before an entry was dropped is not stored after it. The guard may be one counter
  for the whole cache.

## 5. Fresh reads

With `fresh=True` the reader goes to the database, never gives a value from the cache, and stores what it read.

These read fresh, every time:

- Whatever `Checkout.place_order` reads, in the method itself and in all that it calls.
- The stock page of the back office (`admin.py`).

All others read without it: product pages, the preview of a basket, feeds, screens, pick lists, reports, and the reorder
watcher.

## 6. When the database is down

If the service raises `StorageUnavailable`, a read without `fresh` may give an entry that is older than its time, up to
`STOCKROOM_CACHE_STALE_SECONDS` after it was stored. A fresh read raises. An entry that a write dropped is gone and
never comes back in this way. `get_levels` gives such old entries for all that it lacks, or raises.

## 7. Size

There are at most `STOCKROOM_CACHE_MAX_ENTRIES` entries. Beyond that the entry goes that nobody has read or stored for the
longest time.

## 8. Threads

Everything in `stockroom/cache/` can be called from any thread at any time.

## 9. The switch

With `STOCKROOM_CACHE_ENABLED=0` the readers get `StockService` itself. So its reading calls take `fresh` too, and don't
need to do anything with it.

## 10. Counting

The store counts hits and misses for the page `/internal/cache`. A read with `fresh` counts as neither. The page also shows
how long the least used entry was not used. If that is seconds and not minutes, the cache is too small.
