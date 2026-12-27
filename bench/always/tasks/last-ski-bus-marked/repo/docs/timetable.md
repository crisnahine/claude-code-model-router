# The timetable

`data/timetable.json` holds the season and its routes. The bus company sends it once, in November. `data/changes.json`
holds the buses that won't run. The office writes that one, often on the same morning.

## Days of service

A day of service starts with the first bus in the morning and ends with the last one of the night, and the last one can
leave after midnight. Its times just go on counting then: `24:50` on a Friday is ten to one on Saturday morning, and
that bus still belongs to Friday.

The season's `first` and `last` are days of service, and so are the days of a run and the days in `changes.json`.

## Routes and runs

A route is a line in one direction. Its `stops` stand in the order of the ride, each with the minutes since the start. One
line has at least two routes, and it can have more: line 3 reaches the gondola by the school in the morning and by the
sawmill for the rest of the day.

The `runs` of a route:

| Field | Meaning |
| :-- | :-- |
| `days` | the days of the week, as `mon` to `sun` |
| `starts` | when a bus starts at the first stop, as a list of times |
| `every`, `until` | with these, a bus also starts every so many minutes after the last of `starts`, up to and including `until` |
| `ends` | the stop where these buses end, when that isn't the route's last one |
| `skips` | stops where these buses don't call |

A bus goes *to* the stop where it ends, and that's the name on its front. Nobody can get on there, so that stop has no
departure of that bus.

## Changes

`changes.json` has a list for each day that has any. An entry names a bus by its `line`, the last stop of its `route` and
the `start`, the time it leaves the first stop, as the timetable has them.
