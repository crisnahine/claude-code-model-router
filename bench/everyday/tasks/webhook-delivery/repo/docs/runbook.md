# Runbook

## Where it runs

The office server runs `python3 -m stallbook serve` under the service manager, and the web shop's machine runs a second
process on the same file over the shared disk. Only the office's process runs the background jobs: the web shop's has
`STALLBOOK_TICK_SECONDS` set to a year.

## Every night

A timer runs `python3 -m stallbook nightly` at 03:30 and mails the line it prints. The figures should be of the same size
from one night to the next. No events deleted for some days in a row means that a reader of the log is stuck: compare the
table `cursors` with the last `seq` of `events`.

## Every month

`python3 -m stallbook report takings 2026-02-01 2026-02-28` goes to the bookkeeper, with `report unpaid`. Then
`python3 -m stallbook audit`. If the chain breaks, stop the service, keep the file and ring Ottoline Farrant.

## Before a market day

`python3 -m stallbook report occupancy 2026-03-07` at 16:00 on the day before. The market manager takes the printout along.
A market with less than a third of its pitches taken is worth a call to the traders on the waiting list.

## When something is wrong

- **"database is locked" in the log.** Something held a transaction for more than five seconds. It is nearly always a job that
  waits for another server inside a transaction. Find out which job was running and take the waiting out.
- **Traders get no e-mail.** Look at `SELECT kind, tries, COUNT(*) FROM notices WHERE sent_at IS NULL GROUP BY 1, 2`. Tries
  at 8 means that the relay refused for a while. Setting `tries` to 0 sends them again.
- **A trader can't book.** Error `trader_flagged`: the risk score is 60 or more. A manager can lower it. The trader must
  not be told about the score itself.
- **The disk is full.** SQLite needs room for its journal, about the size of the file. Move the backups, not the database.

## Upgrades

Stop the service, copy the file, start the new version. The first process that opens the file runs the migrations. There is
no way back but the copy.
