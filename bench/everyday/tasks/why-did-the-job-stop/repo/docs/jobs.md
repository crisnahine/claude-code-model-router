# The jobs

| Job | When (UTC) | What it does |
| :-- | :-- | :-- |
| `import north` | every day, 01:40 | loads the feed files of the north |
| `import south` | every day, 02:10 | loads the feed files of the south |
| `import coast` | every day, 02:40 | loads the feed files of the coast |
| `estimate` | Sundays, 03:30 | gives a value to the meters that nobody has read for 100 days |
| `bill` | Monday to Friday, 04:00 | sends the billing cycles that are due to the printer |
| `purge` | every day, 05:00 | deletes feed files from the archive after 60 days |

All jobs share one count of runs. The log names each run by its number, its job and, for an import, its area:
`[4310 import north]`. Anybody with access to the server can start a job by hand; the log then says who did.

## Import

The crews walk their routes from Monday to Saturday. The handhelds send one feed file for each area and working day in
the evening, numbered without gaps: `south-0398.csv` is followed by `south-0399.csv`.

- Files are loaded strictly in the order of their numbers, since a reading only makes sense on top of the one before it.
  A file whose predecessor hasn't come in waits.
- A file goes to the database in batches. Each batch is loaded whole or not at all. The database keeps count of the
  batches that it has, so the next run goes on with the first one that is missing.
- When a batch fails, the run stops there and ends with the status `failed`. Files that come after it stay where they are.
- After the last of its attempts (`attempts` in the settings) a file is parked. From then on the import doesn't try it
  any more. That's no error, so the run ends with the status `ok`. Somebody has to look at the file and set it free with
  `python3 -m nightly release FILE`.
- A file that is loaded to the end moves from the inbox to the archive.

## Estimate

An area is left out as long as one of its feed files waits, because the readings may be in there. It gets its estimates
on the first Sunday on which no file waits.

## Bill

`config/cycles.csv` has the cycles and the day on which each is due. A cycle is billed in the first run on or after that
day in which no feed file of its area waits, and stays open until then.
