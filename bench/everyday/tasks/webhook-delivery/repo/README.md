# Stallbook

Penhallow Markets runs eight street markets. Stallbook keeps their pitches, the traders who book them, the bookings and
the invoices, and it answers a small HTTP API that the counter screens and the web shop use.

It is Python 3.9 and the standard library alone, with one SQLite file. There is nothing to install.

```bash
export STALLBOOK_DB=/tmp/stallbook.db
export STALLBOOK_TOKENS='{"dev": ["me", "manager"]}'
python3 -m stallbook seed seed/markets.json
python3 -m stallbook serve
curl -s -H 'Authorization: Bearer dev' http://127.0.0.1:8090/v1/markets
```

Tests: `python3 -m unittest discover -s tests -t .`

| Page | What it holds |
| :-- | :-- |
| [architecture.md](docs/architecture.md) | The parts, and the rules that hold them together |
| [conventions.md](docs/conventions.md) | Time, money, IDs, JSON, errors and tests |
| [events.md](docs/events.md) | The event log and the catalogue of events |
| [http-api.md](docs/http-api.md) | The API |
| [webhooks.md](docs/webhooks.md) | Sending events to partners. Agreed, not built yet |
| [pricing.md](docs/pricing.md) | What a pitch costs and what becomes of the money when a booking is cancelled |
| [configuration.md](docs/configuration.md) | Every setting |
| [runbook.md](docs/runbook.md) | Running it |
| [decisions.md](docs/decisions.md) | Why things are as they are |
