# Suppliers

A supplier's `terms` have what we've agreed with it. What isn't in them is as in the last column:

| Term | | Without it |
| :-- | :-- | :-- |
| `leadDays` | An order of today can arrive this many days later at the earliest | 1 |
| `deliversOn` | The days of the week on which it delivers, 1 for Monday to 7 for Sunday. There is always at least one | 1 to 6 |
| `minOrderCents` | It doesn't take an order that is worth less | 0 |
| `approvalCents` | An order that is worth more waits for purchasing | 50000 |

All of them have agreed to this:

- Vans come in the late morning, when the baking of the day is over.
- What is missing in a delivery comes with a later one, without a new order. No goods are dropped.
- Public holidays are arranged by phone. The program knows nothing about them.
- An order that comes twice with the same number is one order.
- If an order reaches them too late for its delivery day, the goods come with the next van after it.
