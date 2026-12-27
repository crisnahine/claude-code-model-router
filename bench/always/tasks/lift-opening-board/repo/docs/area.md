# The area

`data/area.json` describes Skarnfell. It changes once a year. Other resorts of the group will use the program too, with a file of
their own, so nothing in the code may know our lifts by name.

| Part | What is in it |
| :-- | :-- |
| `valley` | the places where guests arrive in the morning and go home from, by car or by bus |
| `gauges` | the wind gauges, by their `id` and `name` |
| `zones` | the avalanche zones, by their `id` and `name` |
| `lifts` | the lifts, in the order of the board |
| `pistes` | the pistes, in the order of the board |

A **place** is only a name, such as `saddle`. It exists because a lift or a piste starts or ends there.

A **lift** has:

| Field | Meaning |
| :-- | :-- |
| `id`, `name` | the name for the log and the one for people |
| `from`, `to` | the place where guests get on and the one where they get off |
| `down` | `true` if guests can also ride down, from `to` to `from` |
| `ride` | how many minutes a ride takes, in either direction |
| `first`, `last` | the first and the last minute of the day at which guests can get on, as `08:30` |
| `gauge`, `hold` | the gauge that the lift goes by, and the gust in m/s at which it stops; both `null` for a lift that the wind doesn't trouble |

A **piste** has:

| Field | Meaning |
| :-- | :-- |
| `id`, `name` | the name for the log and the one for people |
| `from`, `to` | the place where it starts and the one where it ends |
| `grade` | `blue`, `red` or `black` |
| `minutes` | how long a slow skier takes |
| `up_to` | the highest avalanche danger at which it can be open, or `null` if it's never in danger |
| `zones` | the avalanche zones that it goes through, often none |

Within one part no two have the same `id`, and no piste has the `id` of a lift. A gauge can have the `id` of a lift that stands beside it.
