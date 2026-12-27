# The journal

The journal is the book. Everything else can be worked out from it, and when two things disagree, the journal is right.

`journal/2026-12.jsonl` holds what happened in December 2026, one entry per line. Files only ever grow. An entry goes to the file
of the month in which it *happened*, at the end, whenever it was entered. So a file isn't in the order of time, and the numbers
in it have gaps.

| Field | Meaning |
| :-- | :-- |
| `seq` | the number of the entry; each new one gets the next number, over all files |
| `at` | when it happened, such as `2026-12-22T14:10` |
| `entered` | when it was entered |
| `by` | who says so |
| `kind` | `run`, `fitted`, `removed`, `tested`, `void` or `note` |

- `run`: the `lift` ran for so many `minutes` until `at`. All of them count for each part that is on the lift at `at`.
- `fitted`: the `part` is on the `lift` from then on. If it was on another one, it isn't any more.
- `removed`: the `part` is in the store from then on.
- `tested`: the `part` was tested. With the `result` `pass` its hours since the test start again at zero. With `fail` they go on
  counting, and the part counts as failed until it passes.
- `void`: the `entry` with that number was a mistake. The book is then as if that entry had never been in it, also for days before
  the void. A void can't be voided itself: one enters the thing again.
- `note`: a `text` for people. It changes nothing.

Entries count in the order in which they happened. Of two with the same `at`, the one with the lower number counts first. When an
entry was entered makes no difference to what it means.
