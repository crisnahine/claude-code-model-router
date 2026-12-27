# The database

- **D1.** A migration that was released is never changed. A new step gets a new file, and `migrate` runs it once, in one transaction.
- **D2.** Dates are text, year first: `2026-11-03`. They are sorted and compared as text.
- **D3.** Quantities are cartons, whole numbers.

| Table | One row for |
| :-- | :-- |
| `products` | a product. `pick_place` is its place on the floor |
| `shelf_lives` | a product that expires, with its days |
| `stock` | a pallet: product, place, day it came in, `quantity`, `reserved` |
| `customers` | a customer, with the days that a lorry needs to get there |
| `orders`, `lines` | an order, and a line of it |
| `reservations` | the cartons on one pallet that one line of an order gets, and how many of them have been picked |
| `sent` | the same after the order has left |

Places are written `R07-12-3`: row, bay and level. Level 0 is the floor, where cartons are picked. Pallets on the other levels are the reserve.
