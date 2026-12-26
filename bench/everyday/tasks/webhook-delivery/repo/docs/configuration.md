# Configuration

Settings come from environment variables. `stallbook/config.py` reads them once, when the process starts.

| Variable | Setting | Default | What it is |
| :-- | :-- | :-- | :-- |
| `STALLBOOK_DB` | `database` | `stallbook.db` | The SQLite file |
| `STALLBOOK_TOKENS` | `tokens` | none | `{"token": ["name", "role"]}` as JSON. Without it nobody gets in |
| `STALLBOOK_HOLD_MINUTES` | `hold_minutes` | 30 | How long a pitch is kept for a trader |
| `STALLBOOK_REFUND_DAYS` | `refund_days` | 7 | From how many days before the market a cancellation is refunded |
| `STALLBOOK_MAIL_URL` | `mail_url` | none | The mail relay. Without it, notices wait |
| `STALLBOOK_MAIL_TIMEOUT` | `mail_timeout_seconds` | 20 | |
| `STALLBOOK_WEBHOOK_TIMEOUT` | `webhook_timeout_seconds` | 10 | For the requests of [webhooks.md](webhooks.md) |
| `STALLBOOK_HOST` | `host` | `127.0.0.1` | |
| `STALLBOOK_PORT` | `port` | 8090 | |
| `STALLBOOK_TICK_SECONDS` | `tick_seconds` | 5 | How often the server runs the background jobs |

The number of tries and the waits between them are not settings, for mail or for webhooks: partners read about them in our
documentation, so they change with a release.
