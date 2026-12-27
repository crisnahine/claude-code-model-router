# Small Hours at Tarn End

What the box office of the Pellinwick Playhouse knows about the seats for our big production this winter, 16 performances from
29 January to 14 March 2027. The stage was changed several times after tickets went on sale in September, and some seats
aren't what we sold any more.

| Path | What is in it |
| :-- | :-- |
| `policy/changed-seats.md` | What we do for people whose seats got worse. |
| `policy/prices.csv` | The price list. |
| `house/seats.csv` | Every seat: the area, the row, the price band and where it is. |
| `stage/log.md` | Every version of the stage plan, and what became of it. |
| `stage/plans/` | The versions themselves. `stage/reading-a-plan.md` explains them. |
| `sales/performances.csv` | The performances. |
| `sales/P01.csv` to `sales/P16.csv` | The tickets of each performance, as exported on 14 December at 09:00. |
| `sales/changes.csv` | What was changed at the counter and online since then, up to 18 December, in the order in which it happened. |
| `people/bookings.csv` | Who made each booking. |
| `letters/` | What we already wrote to people, and what they answered. |

**The exports.** One line for each ticket. `paid_pence` is what was paid for it, after any offer. `sold_as` is what we said
about the view when it was sold: `full` or `restricted`. A line of the type `hold` is no ticket: the theatre keeps that seat
back for itself.

**The changes.** A `return` is a ticket that came back, and it is gone. An `exchange` moves a ticket from `performance` and
`seat` to `to_performance` and `to_seat`. It stays in its booking and keeps its type. `paid_pence` is then what was paid for it in
all, and `sold_as` is about the new seat. A `sale` is a new ticket.

**The letters.** The name of a file is the day on which they went out. There is one line for each ticket that a letter was about,
with what we offered and what the answer was. An empty `answer` means that nobody answered. Whoever accepted a move had the new
seats by the time of the export.

Seats are written as row and number, `C14`. Money is in pence everywhere.
