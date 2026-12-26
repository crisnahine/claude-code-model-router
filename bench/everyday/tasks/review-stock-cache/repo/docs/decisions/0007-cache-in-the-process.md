# 7. The stock cache lives in the process

Accepted, 2026-10-19.

Product pages ask for about 300 levels a second at noon, and nine in ten ask for the same 900 items. Each question opens a
snapshot, and a kit needs up to ten queries. The database file is on network storage, so a level takes 4 to 20 ms.

**Decision.** We put a cache in front of `StockService`, inside the process, as a reader with the same calls.

- There is one process, so nothing has to be shared with another. If we ever start a second one, this decision falls.
- Writes keep going to `StockService`. The cache learns of them from the events.
- An entry lives for 30 seconds, to bound what the nightly count can make wrong.

**What we don't do.** We don't make threads wait for one another when they miss the same entry. Two of them then ask the
database for the same thing, which is what happens today for every request. We don't fill the cache at the start, and we
don't remember that a SKU is unknown.

**A simple guard is enough.** A value that was read before a write must not get into the cache after the write has
dropped the entry. To know that, one counter for the whole cache will do, which goes up with every drop. It throws
away some values that would have been fine, and each of those costs one more read. At our 20 writes a second that is
cheap.
