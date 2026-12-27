# The files in data/

All are JSON in UTF-8. Amounts are whole cents, days are `YYYY-MM-DD`, rates are whole per cents. A list with `from` in it is
sorted by it, oldest first, and an entry holds until the next one begins.

## products.json

| Field | |
| :-- | :-- |
| `sku` | The short name that the desk types. |
| `name`, `group` | The group is what offers go by. |
| `grams` | What a piece weighs, for `roast`. 0 for what isn't coffee. |
| `prices` | List prices: `[{"from": day, "cents": amount}]`. |
| `quantity_rates` | `[{"from": pieces, "percent": rate}]`, or an empty list. |

## customers.json

| Field | |
| :-- | :-- |
| `code`, `name`, `town` | |
| `zone` | `town`, `valley` or `islands`. See [invoices.md](invoices.md). |
| `standing_rates` | `[{"from": day, "percent": rate}]`. Before the first day there is none. May be empty. |

## offers.json

`[{"name", "for", "from", "to", "percent"}]`. `for` is a SKU or a group, and the offer runs from the first day to the last,
both included.

## coupons.json

`[{"code", "least", "percent"}]` or `[{"code", "least", "cents"}]`. `least` is what the goods must come to.

## orders.json

A list, in the order of the numbers. The program of the accounts office reads this file.

| Field | |
| :-- | :-- |
| `number` | A whole number. |
| `customer` | The code of the customer. |
| `placed` | The day of the order. |
| `state` | `open`, `sent` or `cancelled`. |
| `coupon` | The code, or null. |
| `lines` | `[{"sku", "quantity", "unit", "rate", "agreed"}]`. |
| `history` | `[{"on": day, "what": text}]`. |

In a line, `unit` is what the customer pays for one piece, with the discount taken off already, and `rate` is the discount that
was taken off, 0 if there was none. `agreed` is true for a price that was agreed on the phone. Its `rate` is 0.
