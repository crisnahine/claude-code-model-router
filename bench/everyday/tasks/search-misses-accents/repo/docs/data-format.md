# The data folder

```
data/
  members.csv
  clubs.json
  fees.json
  incoming/<month>-<club>.csv
```

All files are UTF-8.

## members.csv

One line for each member, also for those who have left, in the order of the numbers.

| Column | Meaning |
| :-- | :-- |
| `number` | `M` and four digits. Never used twice. |
| `first_name`, `surname` | As the club sent them, character for character. We never tidy up a name: how it is written is up to the member. |
| `born` | The birthday, as `YYYY-MM-DD`. |
| `club` | The three letters of a club in `clubs.json`. |
| `town` | Where the member lives. |
| `email` | May be empty. Members of a family can share one. |
| `kind` | `rower`, `cox` or `friend`. A friend supports the club and doesn't row. |
| `joined` | The first day as a member. |
| `left` | The last day as a member. Empty for all who haven't left. |

## clubs.json

A list with an object for each club: `code`, `name`, `water` (the lake or the arm of it) and `gates`, how many of our gates
its boathouse has.

## fees.json

For each year the full fee of each kind, in cents. See [fees.md](fees.md).

## incoming/

The files that the clubs sent lately, as they came. See [import.md](import.md).
