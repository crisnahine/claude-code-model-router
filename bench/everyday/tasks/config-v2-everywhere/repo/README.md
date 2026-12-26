# tarnside-jobs

The jobs behind Tarnside Parcels: prices, the sorting belt, notices to customers, manifests from shops, how long we keep records, monthly invoices, and tracking.

| Folder | What is in it |
| :-- | :-- |
| `jobs/` | One module a job. [docs/jobs.md](docs/jobs.md) lists what other repositories call. |
| `config/` | The settings, one folder a job. |
| `confkit/` | Reads the settings: `v1` for INI files, `v2` for JSON files. |
| `tools/` | What finance and the depots run by hand. |
| `samples/` | Real manifests with the names taken out, for trying things. |
| `docs/` | [Operations](docs/operations.md), [what the jobs offer](docs/jobs.md), [config v1](docs/config-v1.md), [the move to config v2](docs/config-v2-migration.md) and [its keys](docs/config-v2-keys.md). |

Python 3.9 or later, and nothing outside its standard library.

```bash
python3 -m unittest discover tests
```

The tests run against the files in `config/`, so a change of a price can break one. Change the test with it.

A job stops at the start when an environment variable that its files name isn't set: `MAIL_PASSWORD`, `SMS_TOKEN` and `SMS_TOKEN_LIVE` for `notices`, `TRACKING_TOKEN` for `tracking`.
