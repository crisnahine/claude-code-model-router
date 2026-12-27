# The commands

`python3 -m oarlist COMMAND`, each with `--data DIR` for a data folder other than `data`. A command that can't do what it
was asked prints one line to stderr and ends with exit code 2.

| Command | What it prints |
| :-- | :-- |
| `find WORD... [--former] [--json]` | The members that the search finds. See [search.md](search.md). |
| `show NUMBER` | All that the register has on a member, a field a line. |
| `list [--club CODE] [--former]` | The members, a line each, in the order of their numbers. |
| `card NUMBER` | The card code of a member. |
| `gate-list [--club CODE]` | `number,code` for everybody who has a card and hasn't left. See [cards.md](cards.md). |
| `check-card CODE` | Whether a card opens the gates, and whose it is. |
| `import FILE --club CODE --on DATE` | Takes a club's file into the register. See [import.md](import.md). |
| `fees YEAR [--club CODE]` | What each member pays for the year, and the sum. See [fees.md](fees.md). |
| `squads YEAR` | How many rowers each club has in each age group. See [squads.md](squads.md). |
| `mailing [--club CODE]` | The addresses for the newsletter, each once, in the order of the alphabet. |

## The line of a member

`find` and `list` print one line for each member: the number, the name, the code of the club and the town, with two
spaces between them. A former member's line ends with `(left DATE)`.

```
M0105  Ingeborg Halvorsen  HAL  Halsund
```

With `--json`, `find` prints a list with one object for each member instead: `number`, `name`, `club`, `town` and `left`,
which is null for those who haven't left. The web service gives the same objects.
