# Operations

## Dashboards

| Figure | Where it comes from | Usual |
| :-- | :-- | :-- |
| Reads per minute | `service.directory.reads` | 200 to 900 in the day, up to 9,000 in the first minutes after a restart |
| Hits and misses | `service.cache.hits`, `service.cache.misses` | 97 of 100 are hits from ten o'clock on |
| Entries | `len(service.cache)` | 20,000 to 35,000 |
| Refused changes | The log | A few a day, mostly circles |

## Alarms

**Reads over 5,000 a minute for ten minutes.** The line to head office is about to fill up. Look for a change that somebody
makes over and over: `service.audit.text()` lists them all. Restarting makes it worse, since the cache starts empty.

**No sync by 03:30.** The HR system was late, or the export contradicts itself. The log has the `SyncError`. Ask HR for a
new export and hand it over by hand. Yesterday's units stay in force until then.

**A person is refused or let in, and shouldn't be.** `python3 -m gatehouse why PERSON FOLDER` explains the right from the
directory. If it says something else than the servers do, keep the access log of that day before you restart: a restart
empties the cache, and with it whatever there was to see. Turn the log into a file for `replay`.

## Restarts

Each night at 04:00, after the sync, one server after the other. Never all at once, and not in the morning.
