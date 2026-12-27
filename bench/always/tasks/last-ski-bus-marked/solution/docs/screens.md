# What the screens get

`python3 -m skibus next STOP` prints the next departures from a stop, six of them unless `--count` says otherwise. It
looks as far as the end of the next day of service. `--at` stands in for the clock.

As text, for the small screens, each departure is a line: the time, the line, the destination, and `in 5 min` when it
leaves within the hour, or `cancelled`. The last bus has ` - last bus` at the end of its line.

```
16:45  1    Varn Gondola            in 5 min
16:52  3    Varn Gondola            cancelled
17:55  1    Old Bridge - last bus
```

With `--json`, for the large screens, it's an object with the `stop`, the time `at` which it was asked, and the
`departures`. Each departure has these fields:

| Field | Type | Meaning |
| :-- | :-- | :-- |
| `time` | string | when it leaves, as `2027-01-15T16:45` |
| `line` | string | the line |
| `to` | string | where the bus ends |
| `cancelled` | boolean | whether it is cancelled; the screens strike it out |
| `last` | boolean | whether it is the last bus |

A departure is the last bus when no other bus of its line leaves the stop for the same destination later on that day of
service ([timetable.md](timetable.md)). Cancelled buses don't count and are never the last one.
