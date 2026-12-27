# The stock

A batch in `batches.json` has `article`, `lot`, `expires` (the last day on which it may be used), `received` (a day), `pieces` and `status`,
`free` or `blocked`. A batch stays in the file when it's used up, with 0 pieces.

Nothing changes `pieces` without a movement. `movements.json` has them all, the oldest first:

| Field | |
| :-- | :-- |
| `id` | `M-` and a number with six digits, one more than the last one |
| `at` | when it was booked |
| `kind` | `received`, `counted`, or what another page adds |
| `article`, `lot` | the batch |
| `pieces` | what the batch gained, or lost with a minus. Never 0 |
| `ref` | what it was for, or `null` |

So the movements of a batch always add up to its `pieces`. `src/stock.js` is the only place that touches the two files. Blocking a batch
is no movement.
