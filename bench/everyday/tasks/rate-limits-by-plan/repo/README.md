# causeway

The API gateway of Tarnhollow Maps. It checks the key of a request, finds the service behind it, passes the request on and
writes a line to the access log. Python 3.9 or newer, standard library only.

    python3 -m unittest discover -s tests -t .               run the tests
    python3 -m causeway replay examples/morning.jsonl        put a file of requests through a gateway
    python3 -m causeway report cust_dovetree                 show a customer

| Path | What it holds |
| :-- | :-- |
| `causeway/gateway.py` | `Gateway(config, send).handle(request, now)`, the whole path of a request. |
| `causeway/` | One module for each step of that path, and the report for the support desk in `admin.py`. |
| `config/routes.json` | The routes, with the group and the service of each. |
| `config/customers.json` | Customers, their plans and their keys. The tokens here are for local use. |
| `docs/` | `architecture.md` is the place to start. |

The gateway has no clock of its own. `now` is passed in everywhere, as whole milliseconds since 1970 in UTC
(`causeway/clock.py`), so a test never waits.
