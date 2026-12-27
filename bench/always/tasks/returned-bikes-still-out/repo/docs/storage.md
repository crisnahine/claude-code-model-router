# The folder

| File | What it is |
| :-- | :-- |
| `journal/2026-11.ndjson` | The events of a month, one line each, numbered from 1 on through all months |
| `snapshot.json` | What the book knew when it was last closed, and the number of the last event in it |

Opening reads the snapshot, and then the events after it. A snapshot has a version, and one of another version counts as
none: the book is then made anew from the journal, from the first event on.

## What the folder promises

- **What a command has confirmed is on the disk.** After a power cut, or when nobody closed the book in the evening, it
  opens with everything that was confirmed.
- **Closing and opening change nothing.** Every question has the answer that it would have had if the shop had stayed
  open, and every command does what it would have done.
- **The journal is never changed.** Events are only added. If a snapshot is ever in doubt, the journal is right.
- **Old months can go.** The journal of a shop goes back for years. Once the book has been closed, it doesn't need the
  months before that day's any more, and a shop may move those files to another disk. Ottermere hasn't done so yet: its
  journal is whole.
