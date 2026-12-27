# The data folder

| File | What it holds |
| :-- | :-- |
| `points.json` | The metering points, a JSON list. The commands go through them in this order |
| `holidays.json` | The public holidays in the grid area, a JSON list of dates |
| `profiles/<point>.csv` | The values from the gateways |
| `registers/<point>.csv` | Readings of the meter's register |
| `substitutes/<point>.csv` | New: see [Substitute values](substitute-values.md) |

## `points.json`

```json
[
  { "id": "QM-104", "name": "Dairy, cold store", "kind": "load", "check": "QM-105" },
  { "id": "QM-105", "name": "Dairy, cold store, second meter", "kind": "load", "check": null }
]
```

`kind` is `load` for customers and `solar` for solar roofs and parks. `check` is the point of a second meter on the same line,
or `null`.

## `profiles/<point>.csv`

```
start;wh;flag
2026-10-05T22:00:00Z;1250;
2026-10-05T22:15:00Z;1310;doubtful
```

One row for each quarter hour that the gateway sent, in the order of time: when it began, its energy in whole watt-hours, and a
flag. The gateway flags a value as `doubtful` if it had trouble with the meter at the time. A quarter hour for which nothing came
has no row. A point for which nothing ever came has no file.

## `registers/<point>.csv`

```
at;wh
2026-10-05T22:00:00Z;48210250
```

Now and then we read the register of a meter itself, always at the full quarter hour. It counts up all the energy in watt-hours, also
while the gateway is offline. The difference between two readings is the energy that flowed between them. Not every point has such a
file.
