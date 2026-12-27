# The alarm file

`alarms.ini` has the rules that Coldwatch goes by. `python3 -m coldwatch check` says whether it can be read.

## A rule

    [rule cellar too warm]
    rooms = K* !K3
    measure = temperature
    level = alarm
    above = 7
    for = 15m
    tell = duty office
    tell off hours = duty
    again = 20m

| Key | Meaning |
| :-- | :-- |
| `rooms` | Names and patterns with `*`, with spaces between them. `!` in front leaves out what would be in otherwise |
| `measure` | What the sensors send: `temperature` in °C, `oxygen` in mg/l, `power` in kW, `door`, which is 1 while it's open and 0 while it's shut, and `silence`, the minutes since the room's sensors were last heard |
| `level` | `warning` or `alarm` |
| `above`, `below` | The limit. A rule has one of the two. The value itself is still fine |
| `for` | How long the value has to be beyond the limit before anybody is told, in minutes or hours: `15m`, `6h` or `6h15m`. `0m` is at once |
| `tell` | The groups that are told in working hours, with spaces between them |
| `tell off hours` | The groups that are told at any other time |
| `again` | After how long they are told again if nobody has confirmed, or `never` |
| `off` | `yes`: there is no such rule for these rooms. `rooms`, `measure`, `level` and which side of the limit are all that counts then |

The groups are `office`, `duty`, `technicians` and `tanks`. What stands behind `rule` is for people, but no two may be the same.

`[defaults]` has values for the keys `for`, `tell`, `tell off hours` and `again`. They hold for every rule in the file that doesn't have the
key itself.

## Which rule holds

A room has at most one rule for each measure, level and side of the limit. When several in the file fit, **the last one holds**, as a
whole: nothing is taken from those before it.
