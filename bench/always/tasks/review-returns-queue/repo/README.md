# Box office of the Corven Street Theatre

Seats, baskets, orders and returned tickets, behind the web shop and the counter. Python 3.9 and SQLite, standard library only.

    python3 -m unittest              # all tests
    python3 -m boxoffice.jobs FILE   # what cron runs every minute, on the database in FILE

| Path | What is in it |
| :-- | :-- |
| `boxoffice/web.py` | What the web shop and the counter call. |
| `boxoffice/sales.py` | Baskets, buying, giving tickets back. |
| `boxoffice/seats.py`, `boxoffice/orders.py`, `boxoffice/performances.py`, `boxoffice/customers.py` | What the database holds. |
| `boxoffice/waiting.py`, `boxoffice/offers.py` | The queue for tickets that come back, and the offers to it. |
| `boxoffice/jobs.py`, `boxoffice/report.py` | What runs every minute, and the sheet for the evening. |
| `boxoffice/migrations/` | The tables. |
| `docs/` | How it is all meant to work. |

Start with [the conventions](docs/conventions.md) and [seats and sales](docs/seats-and-sales.md). [The returns queue](docs/returns-queue.md) is the newest part.
