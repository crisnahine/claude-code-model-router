# The journal and the notices

## Journal

Whatever changes the hub leaves an entry. Each has `at`, the time of the command, and `what`. The rest depends on `what`:

| `what` | Other fields | When |
| :-- | :-- | :-- |
| `booked` | `box`, `to` (the train) | `book`, one entry for each box |
| `in` | `arrival`, `time` | `in` |
| `gone` | `train` | `gone` |

## Notices

A notice goes to one customer. It has `at`, `customer` (the code), `subject`, and `lines`, a list of sentences. A customer whose `notices` is false gets none.

Times in a notice are written the way people say them: `4 Nov at 06:10`.
