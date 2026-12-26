# What a day's report says

The tills of our shops send events, and `tally` keeps the report of each day. `Service(folder)` starts it on its folder,
`take(events)` gives it a batch, and `report(day)` returns the report of a day such as `"2026-11-02"` as a dict.

| Event | Fields besides `id`, `kind` and `at` |
| :-- | :-- |
| `sale` | `shop`, `item`, `qty` (a whole number from 1), and at times `off`, a discount in per cent as text, `"7.5"` |
| `void` | `sale`, the id of a sale that is taken back |
| `price` | `item`, `price` in euros as text, `"2.35"` |

`at` is when the till made the event, in seconds since 1970, at times with a fraction. A day is a day in UTC.

- The price of a sale is that of the last `price` event for its item at or before the sale's own `at`, from whatever day.
  Of two at the same `at`, the one whose id sorts last holds.
- The amount of a sale is quantity times price less the discount, rounded to the cent, half a cent up.
- A sale that is taken back is in no figure. A `void` counts whenever it was made and for a sale of any day.

| Key | What it holds |
| :-- | :-- |
| `day` | The day asked for |
| `sales` | How many sales the day had |
| `unpriced` | How many of them have no price. They count in `sales` and `top` and nowhere else |
| `revenue` | The sum of the amounts, in cents |
| `by_shop` | Cents by shop, for each shop with a priced sale |
| `median` | The middle amount in cents, the lower of the two middle ones when their number is even, `None` without one |
| `largest` | The id of the sale with the highest amount. Of equals the earliest by `at`, then the id that sorts first. `None` without one |
| `top` | The five items sold most, `[item, quantity]`, most first, equals by name |

**The report of a day follows from the events that have arrived and from nothing else.** The order they came in, how they were
cut into batches, how often one came, whether the service was started anew between two batches, on which
machine it runs and which reports were asked for before make no difference. Tills are offline for hours or weeks and then
send all they have, some of it again. An event that comes again is the same in every field.

The live board asks for a report after every batch, so a report can't go through every event there is: with 90,000 events on 60
days taken, 400 batches of 10 events with a report after each have to be through in 20 seconds. A start may read
everything once, and has 20 seconds as well.
