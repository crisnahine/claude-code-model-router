# The files of a store

| File | What it has |
| :-- | :-- |
| `clocks.json` | For each buoy and setting, how many seconds the clock is ahead. |
| `log.txt` | Readings as the buoys sent them: running number, buoy, setting, what the clock showed, wave, gust, pressure. |
| `segments/000012.seg` | Readings that have left the log, with their time in UTC. |
| `state.json` | The running number of the next reading, and the number of the next segment. |

Each reading that we receive gets a running number, in the order in which they come. No number is given twice. Clocks and
times are in seconds since 1970, waves, gusts and pressures in tenths.

At the end of a `take`, when the log holds 200 different readings or more, all of them go into a new segment and the log
begins anew.

## A segment

The first line is a header in JSON, and after it comes a line for each reading:

    TN1 1786699200 5123 14 98 10162

That's the buoy, the time in UTC, the running number, wave, gust and pressure. The lines are in the order of buoy and time,
and a segment has one line at most for a buoy and a time. In the header are

- `format`, which is 1,
- `rows`, the number of readings,
- `first` and `last`, buoy and time of the first and the last reading,
- `index`: buoy, time and place of the 1st, 33rd, 65th ... reading. The place is in bytes, counted from the end of the header.

The weather office reads our segments with a program of its own that goes by this page. It refuses another format, and
leaves out what it doesn't know in a header.

A segment that is written doesn't change any more, since the backup copies each one just once, by its name. Tidying puts all
segments into a new one and removes them.
