# Stockroom

Stockroom keeps the stock figures of Fennimore Trail Supply, a shop for camping and climbing gear. It answers one
question many thousand times an hour: how many of this item can we sell, in this warehouse, through this channel?

The product pages, the basket, the marketplace feeds and the screens in the shops all read from it. Orders, deliveries,
corrections and moves between warehouses write to it.

## Layout

| Folder or file | What it holds |
| :-- | :-- |
| `stockroom/service.py` | `StockService`: every rule on stock, and every write |
| `stockroom/repository.py` | The SQLite tables, transactions and snapshots |
| `stockroom/events.py` | The event bus and the events |
| `stockroom/cache/` | The cache in front of the service (new, see `change/`) |
| `stockroom/checkout.py`, `api.py`, `admin.py` | What the web shop and the back office call |
| `stockroom/feeds/` | Figures for the marketplaces and for the screens in the shops |
| `stockroom/jobs/` | The nightly count and the reorder report |
| `stockroom/picking.py`, `shipping.py`, `suppliers.py`, `replenishment.py` | Work around an order and around a purchase |
| `data/` | The catalogue, the kits and the opening stock that a new installation loads |
| `docs/` | How things must behave. Where code and document differ, the document is right |
| `change/` | The change under review: what its author says about it, and the diff |

## Running it

Python 3.9 or later, with no packages.

```
python3 -m unittest discover -s tests -t .
python3 -m stockroom.cli load data stock.db
python3 -m stockroom.cli level stock.db HAL TARP-3X3 --channel web
```

## Documents

- [Identifiers](docs/identifiers.md): SKUs, warehouse codes, channels, order numbers.
- [The stock service](docs/stock-service.md): what a caller can rely on.
- [Kits](docs/kits.md): items that are packed from other items.
- [Events](docs/events.md): who is told of a write, and when.
- [The stock cache](docs/stock-cache.md): the rules that the change under review has to keep.
- [Operations](docs/operations.md): the process, its settings and the nightly jobs.
