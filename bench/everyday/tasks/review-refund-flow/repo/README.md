# Larkmoor shop backend

The backend of the Larkmoor Supply web shop: catalogue, orders, stock, the ledger and refunds. Python 3.9 and SQLite,
standard library only.

    python3 -m unittest            # all tests
    python3 -m shop.admin --help   # what staff do from a shell
    python3 -m shop.jobs.runner    # the nightly jobs

| Folder | What is in it |
| :-- | :-- |
| `shop/` | Orders, stock, the ledger, the daily report and what else the parts share |
| `shop/refunds/` | Refunds, from the request to the settled entry |
| `shop/api/` | The HTTP API, for customers and for the staff pages |
| `shop/jobs/` | What cron runs at night |
| `docs/` | How the parts are meant to work |

The documents that everybody should know are [conventions](docs/conventions.md), [refunds](docs/refunds.md), the
[payment provider](docs/payment-provider.md) and the [ledger](docs/ledger.md). [Operations](docs/operations.md) is for
whoever is on call, and [orders](docs/orders.md) says what an order goes through.
