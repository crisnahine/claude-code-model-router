# The life of an order

An order is `open` from the call until the van leaves, then it is `sent`. Or the customer thinks better of it, and it is
`cancelled`. Only an open order can be changed, sent or cancelled.

## Placing

`place` gives the order the next number. It has a line for each product, and a product has one line at most.

## Changing

| Command | What it does |
| :-- | :-- |
| `add` | A line for a product that the order doesn't have yet. |
| `change` | Another number of pieces for a line. |
| `remove` | Takes a line out. The last line can't go: cancel the order instead. |
| `move` | Books the order on another customer. |
| `coupon` | Puts a coupon on the order, in the place of the one that was there. |

What the lines cost after a change is in [discounts.md](discounts.md).

## Repeating

`repeat` places a new order for the same customer, with the products and the numbers of pieces of an old one, whatever
became of that. It is as if the customer had read them out to us again. Only the agreed prices are taken over as they
were. The coupon isn't: it was for the old order.

## What we write down

Each order has a history: the day and what was done, a line for each command. Nobody edits it.
