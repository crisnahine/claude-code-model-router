# The log of a day

Each day has a file, `data/log/2027-01-16.log`. It is plain text, so that people can read it when the program doesn't run. A line has
the time, the kind of entry, what it is about, and a value for those kinds that have one. What stands after ` # ` is for people.

```
07:52 checked crow  # Ilse
08:20 gust ridge 9
09:41 fault mill  # chain
```

| Kind | About | Value | Meaning | In `fellboard log` |
| :-- | :-- | :-- | :-- | :-- |
| `checked` | a lift | | the crew has gone through the morning's list for the lift | `Crow Chair checked` |
| `fault` | a lift | | the lift is broken | `Mill Tow has a fault` |
| `repaired` | a lift | | it works again | `Mill Tow repaired` |
| `gust` | a gauge | 0 to 99 | the strongest gust since the reading before, in m/s | `gust of 9 m/s at Ridge` |

The people at the gauges read them out on the radio every ten minutes, or sooner when it blows.

Lines are in order of time as a rule, but someone can add an entry that was forgotten. Reading sorts them by time. Those with the
same time stay in the order of the file, and later ones count as later.

A line that isn't as above, such as one with a kind or a lift that doesn't exist, is a `LogError` that names the line. `add` refuses
such an entry before it writes.
