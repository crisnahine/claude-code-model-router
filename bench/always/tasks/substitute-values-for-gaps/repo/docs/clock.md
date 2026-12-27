# The clock

All metering points are in one grid area, and its clock is that of `Europe/Berlin`. The time zone of the machine makes no
difference to anything that Loadbook does.

A quarter hour is named by the moment at which it begins, in UTC: `2026-10-06T22:00:00Z`. A day begins at midnight by the clock in
the grid area. So most days have 96 quarter hours, the last Sunday of March has 92, and the last Sunday of October has 100. On
that Sunday in October the clock times from 02:00 to 02:45 come twice, and on the one in March they don't come at all.

A month has the quarter hours of all its days. The day, the month and the clock time of a quarter hour are those of its beginning.

`src/clock.ts` has all of this. Nothing else in `src/` should work with time zones.
