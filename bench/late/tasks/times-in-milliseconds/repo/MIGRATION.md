# Relay 5: whole milliseconds

Relay follows parcels and tells customers about them. Until version 4 every time in it was a number of seconds, some whole, some with a
fraction, and two of last month's faults came from comparing one kind with the other. From version 5 on:

- **Every time and every duration that one function of `relay/` hands to another, returns, keeps in an attribute or takes as a default
  is a whole number of milliseconds**, an `int`. A time is counted from 1970, as before. Where a fraction of a millisecond comes in, it
  is rounded to the nearest, half up.
- Names stay. `ttl`, `at`, `timeout` and the rest are called what they were called; only the unit changes.
- **What others read or write stays as it is, to the letter**: files that customers and partners write or read, headers, tokens, what
  goes over the wire to devices, what the monitoring collects. They are not ours to change, and their own documents give the unit.
  The comments in the code say who is on the other side.
- **Our own files change**: the journal and the database hold milliseconds from now on. Version 4 has left both on every machine, and
  version 5 goes on with them: it reads the old entries right and writes new ones behind them.
- The JSON API is ours, and its version 5 speaks milliseconds.
- `clock.source` and `clock.sleeper` stand for `time.time` and `time.sleep` and stay in seconds. Everything goes through
  `clock.now()` and `clock.sleep()`.
- Nothing else changes: what was late is late, what expired after a minute does so after a minute, and a job keeps the slot it had.
