# Commands

`python3 -m fishhall [--data FOLDER] COMMAND`. The folder is `data` unless it is given.

| Command | Prints |
| :-- | :-- |
| `invoice BUYER WEEK` | The [invoice](invoices.md) of the account that this number belongs to |
| `statement VESSEL WEEK` | The [statement](statements.md) of a vessel |
| `day DAY` | For each species sold on that day the boxes, the weight and what they brought |
| `clocks` | The lot on each clock, how many of its boxes are left, and which three come next |
| `crates` | For each account the crates that it has: one for each box that it bought and kept, less those brought back |
| `status` | How many events there are, from which snapshot the command started, and how many events it read after that |

The day of a sale is the day on which somebody pressed, also when a box comes back later.

    $ python3 -m fishhall status
    Events in the journal: 1204
    Started from: 1031
    Read after that: 173

`Started from: 0` means that there was no snapshot to start from.
