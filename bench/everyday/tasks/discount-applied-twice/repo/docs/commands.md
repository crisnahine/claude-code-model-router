# Commands

`python3 -m orderdesk COMMAND`. A command that can't do what it was asked changes nothing, prints a line to stderr and ends
with exit code 2.

| Command | |
| :-- | :-- |
| `place CUSTOMER SKU=PIECES... [--price SKU=AMOUNT]... [--coupon CODE] --on DAY` | Enters an order. |
| `repeat ORDER --on DAY` | Enters an order again, as a new one. |
| `add ORDER SKU=PIECES [--price AMOUNT] --on DAY` | Adds a line. |
| `change ORDER SKU=PIECES --on DAY` | Sets the pieces of a line. |
| `remove ORDER SKU --on DAY` | Takes a line out. |
| `move ORDER CUSTOMER --on DAY` | Books the order on another customer. |
| `coupon ORDER CODE --on DAY` | Puts a coupon on the order. |
| `send ORDER --on DAY`, `cancel ORDER --on DAY` | The van has left, or the customer doesn't want it. |
| `show ORDER [--json]` | The order with its sums and its history. |
| `invoice ORDER` | The invoice. |
| `orders [--customer CODE] [--open]` | A line for each order. |
| `roast` | The kilos of each coffee in the open orders. |
| `month YYYY-MM` | What each customer ordered in a month, without VAT and without the cancelled orders. |

`--on` is the day of the command. The desk's shortcut fills in today.

The commands that enter or change an order print it as `show` does. `show --json` prints one object: `number`, `customer`,
`placed`, `state`, `coupon`, `lines` (as in `orders.json`, with `sum` for each) and `goods`, `coupon_off`, `delivery`, `vat`
and `total`, all in cents.
