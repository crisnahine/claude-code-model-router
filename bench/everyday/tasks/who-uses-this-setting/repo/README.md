# Inkwarren

Everything behind the photo lab: customers send us their pictures from the web shop, by mail or through a partner, and we make
prints, calendars and photo books of them.

| Folder | What is in it |
| :-- | :-- |
| `services/` | What runs all the time. `deploy/compose.production.yml` says how each is started. |
| `jobs/` | What runs at a fixed time, from `deploy/crontab` through `jobs/run.sh`. |
| `scripts/` | What the people in the lab start by hand, on the production host. |
| `common/` | What they share: settings, limits, the photo store, the queues, a small web layer. |
| `config/` | The settings. [docs/settings.md](docs/settings.md) explains the layers. |

[docs/architecture.md](docs/architecture.md) has the way of a photo through the house, [CONTRIBUTING.md](CONTRIBUTING.md) the
house rules. The tests run with `python3 -m unittest discover -s tests`.
