# Meterhouse

Meterhouse keeps the sub-meters of buildings that share one supply, knows who lives behind them, and works out what each tenant pays for a month. Fenwick & Loam Property Services runs it for its houses in Orrelby and Pell. The caretakers and suppliers send files, the office looks at them in the portal, and at the start of a month the statements go out.

This repository is the server: a database, the rules and an API. The portal is a web page with a repository of its own and talks to the API alone.

## Start

It needs Python 3.9 or later and nothing else.

```bash
python3 -m meterhouse --db try.db init samples/setup.json
python3 -m meterhouse --db try.db import --token sample-clerk quayside readings samples/readings-quayside-2026-*.csv
python3 -m meterhouse --db try.db import --token sample-clerk quayside tenants samples/tenants-quayside.csv
python3 -m meterhouse --db try.db import --token sample-clerk quayside tariffs samples/tariffs-*.csv
python3 -m meterhouse --db try.db statement quayside 4B 2026-11
python3 -m meterhouse --db try.db serve
```

`import --check` looks at files and keeps nothing.

## Where things are

| Page | What it is about |
| :-- | :-- |
| [docs/architecture.md](docs/architecture.md) | The parts, the way of an upload through them, and the tables |
| [docs/api.md](docs/api.md) | The addresses, the roles and the answers |
| [docs/uploads.md](docs/uploads.md) | The files that people send: what each kind holds and how it is checked |
| [docs/errors.md](docs/errors.md) | Every code with which a request can be refused |
| [docs/billing.md](docs/billing.md) | From two readings to an amount in euros |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How we work on the code |

The tests run with `python3 -m unittest discover -s tests -t .`.
