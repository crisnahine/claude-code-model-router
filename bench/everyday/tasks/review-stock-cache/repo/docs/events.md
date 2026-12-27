# Events

`EventBus` tells the rest of the process what `StockService` wrote.

- **It is synchronous.** `publish` calls every handler, one after another, in the thread that publishes, and returns when
  the last one has returned. There is no queue.
- **Handlers run in the order in which they subscribed.** `app.py` attaches the cache first, since handlers after it read
  levels.
- A handler that raises is logged, and the others still run. A write that was committed doesn't fail because of a
  handler.
- **An event tells of something that has happened.** It is published after its transaction has committed, never inside
  it. Other threads read through their own database connections, and see a write only once it is committed.

## The events

| Event | Published by | Fields |
| :-- | :-- | :-- |
| `StockChanged` | `receive`, `adjust`, `reserve_order`, `release_order`, `ship_order`, `transfer` | `sku`, `warehouses` (each one whose figures moved), `reason`, `kits` |
| `SafetyChanged` | `set_safety` | `sku`, `channel`, `kits` |
| `KitDefined` | `define_kit` | `kit` |

An order with three lines publishes `StockChanged` three times. For a kit in the order, the events name its parts, since
those are what is reserved.

`kits` names every kit that has the SKU as a part. The service looks them up in the transaction of the write, so a
handler doesn't have to ask the database.

## Handlers today

- The cache drops what the event made wrong ([The stock cache](stock-cache.md)).
- `ReorderWatcher` looks whether the item fell below its reorder point, and puts it on the buyers' list.

The [nightly count](operations.md#the-nightly-count) publishes nothing. It writes some 40,000 rows straight to the
tables in one go, and a storm of events would hold it up for an hour.
