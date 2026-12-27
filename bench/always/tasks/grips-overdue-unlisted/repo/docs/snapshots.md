# Snapshots

In winter the journal grows by some three hundred entries a month, and the tablet in the workshop is slow. So when a month is over, the night
job runs `close-month`, which writes down where everything stood at the end of that month: `snapshots/2026-12.json`. An
answer for a later day starts from there and doesn't need to go through all that was before.

A snapshot is a shortcut and nothing more. With or without any of them, every answer is the same. The folder can be emptied at any
time.

Only `close-month` writes snapshots. The questions never write anything, since the tablet has the book read-only.

| Field | Meaning |
| :-- | :-- |
| `format` | the format of the file, `FORMAT` in `ropeyard/snapshots.py` |
| `month` | the month at whose end it was |
| `seq` | the highest number in the journal when the snapshot was made |
| `parts`, `lifts` | where everything stood |

When snapshots of an older version can't be relied on any more, `FORMAT` goes up by one. A snapshot with another format is
passed over as if it weren't there, and is written anew when its month is closed again.
