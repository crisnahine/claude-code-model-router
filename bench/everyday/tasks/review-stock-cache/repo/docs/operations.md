# Operations

## The process

Stockroom runs as one process with 24 worker threads. Each thread has its own connection to the database file, which is in
WAL mode: readers never wait for a writer, and they see the state of the last commit. Writers wait for each other, for five
seconds at most.

There is exactly one process. The shops, the web shop and the jobs all come in through it, or, for the nightly count,
write to the file while it runs. That is why a cache inside the process is enough
([decision 7](decisions/0007-cache-in-the-process.md)).

## Settings

All from the environment, read once at the start. A value that can't be read stops the start.

| Variable | Default | Meaning |
| :-- | :-- | :-- |
| `STOCKROOM_DATABASE` | `stock.db` | The database file |
| `STOCKROOM_WAREHOUSES` | `HAL,HAL-2,NOR,NOR-2,SHP` | Every warehouse |
| `STOCKROOM_ONLINE_WAREHOUSES` | `HAL,HAL-2,NOR` | Those that ship online orders, the preferred one first |
| `STOCKROOM_LOW_STOCK` | `10` | At this network level or below, a customer gets `STOCKROOM_LOW_STOCK_LIMIT` pieces at most |
| `STOCKROOM_LOW_STOCK_LIMIT` | `2` | See above |
| `STOCKROOM_CACHE_ENABLED` | `1` | `0` takes the cache out |
| `STOCKROOM_CACHE_TTL_SECONDS` | `30` | How long an entry is served |
| `STOCKROOM_CACHE_STALE_SECONDS` | `300` | How old an entry may be when the database is down |
| `STOCKROOM_CACHE_MAX_ENTRIES` | `20000` | How many entries there are at most |

## Clocks

`stockroom.clock.Clock` has two. `now()` is the wall clock, for what people read: movements, feeds and lists. The time
server steps it back by up to two seconds now and then. `ticks()` only ever goes forward, at one per second, and is the one
for measuring how long something took or how old something is.

## The nightly count

At 02:15 the count from the handhelds is written over `on_hand`, by `jobs/nightly_count.py`. The shop stays open
meanwhile. The job publishes no events, so for up to 30 seconds after it the pages may show figures from before. We
accept those 30 seconds, and no more: buyers and shops act on the new figures at once.

## The marketplace feeds

Every five minutes `feeds/marketplace.py` writes one file for each marketplace, one straight after the other. Both
marketplaces read the same warehouse and channel. Each gets the level minus the pieces that its contract tells us to hold
back.

## When the database is down

The file is on network storage and goes away for a minute or two, a few times a year. Product pages should live through
that. Orders shouldn't: an order that is taken on old figures costs more than one that is refused.
