# The stock service

`StockService` is the only code that knows what a stock figure means. This page is its contract. Every reader in front of
it, such as a cache, has to keep the same contract.

## A level

`StockLevel` has the `sku`, the `warehouse` (`ALL` in a network level), the `channel` and three figures:

- `on_hand`: how many lie in the warehouse, sold or not.
- `reserved`: how many of those belong to an order that has not left yet.
- `available`: how many this channel may still sell. That is `on_hand - reserved - safety stock`, and never less than 0.

**Safety stock** is a number for each SKU and channel. It is held back in each warehouse, so that a channel stops
selling a little before the shelf is empty. The marketplaces have a high one, since their orders reach us late. The same
item in the same warehouse therefore has three different `available` figures, one for each channel.

## Reading

| Call | Gives |
| :-- | :-- |
| `get_level(sku, warehouse, channel)` | One level |
| `get_levels(skus, warehouse, channel)` | A list with one level for each entry of `skus`, **in the order of `skus`**. A SKU that is asked for twice is there twice |
| `get_network_level(sku, channel)` | The sum over the online warehouses |

**The caller owns what it gets.** Each call gives new `StockLevel` objects, also for a SKU that is there twice. Callers
change them in place, as the marketplace feed does to hold a few pieces back, and nobody else may notice.

**Errors.** `UnknownSku` for a SKU that isn't in the catalogue, `UnknownWarehouse` for a code that isn't in the settings,
`UnknownChannel` for a channel that doesn't exist, and `StorageUnavailable` when the database doesn't answer. `get_levels`
raises for the whole call when one SKU is unknown. New SKUs arrive during the day, so a SKU that is unknown now can be
known a second later.

## Writing

| Call | Does |
| :-- | :-- |
| `receive(sku, warehouse, quantity, reference)` | Books a delivery |
| `adjust(sku, warehouse, delta, reason)` | Corrects a count, up or down, and never below what is reserved |
| `reserve_order(order, warehouse, channel, lines)` | Reserves all lines in one warehouse, or none and raises `NotEnoughStock` |
| `release_order(order)` | Gives the reservation back |
| `ship_order(order)` | Takes the reserved pieces out of stock |
| `transfer(sku, source, target, quantity)` | Moves pieces between warehouses |
| `set_safety(sku, channel, quantity)` | Sets the safety stock |
| `define_kit(kit, parts)` | Sets what a kit is packed from |

Each write is one transaction. It is there as a whole or not at all, and it can fail as late as its commit. When it
returns, it is committed. Each write then tells the [event bus](events.md) what it changed.

`reserve_order` applies the channel's safety stock too, and works the figures out from the tables in its own transaction.
So nothing is ever sold twice, whatever a reader believed before.

## Orders

An order leaves from one warehouse, whole. Checkout picks the warehouse: the first in the order of the settings that has
enough of every line. If there is none, the customer is told so and the order is refused. A wrong pick at that point costs
us the sale: `reserve_order` refuses, and the order is lost although another warehouse could have shipped it.
