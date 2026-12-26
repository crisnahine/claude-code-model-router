# Nightly

The jobs that run at Skelderwick Water while everybody sleeps: they bring in the meter readings that our crews took
during the day, estimate the meters that nobody could read, and send the billing cycles that are due to the printer.

| Path | What is in it |
| :-- | :-- |
| `nightly/` | The jobs. `python3 -m nightly --help` lists them. |
| `config/` | The settings. `production.ini` is what the server uses, on top of `default.ini`. |
| `db/schema.sql` | The tables of the database. |
| `docs/jobs.md` | When each job runs, what it does, and what it does when something is wrong. |
| `docs/feed-format.md` | What a feed file looks like. |
| `docs/incident-file.md` | The facts that we write down after an outage. `docs/incidents/` has the earlier ones. |
| `logs/` | One file a day, copied from the server. |
| `server/` | More copies from the server: the feed files in its inbox and an export of the meters. |
| `tests/` | `python3 -m unittest discover -s tests` |

`logs/` and `server/` aren't part of the program. Whoever looks into an outage pulls them for the area in question and
puts them on a branch, so that everybody looks at the same thing. The copies on this branch are of the **south** and were
taken on 2026-11-10 at 08:30 UTC, after the last run in `logs/`. The database itself never leaves the server.

All times are UTC, in the logs too.
