# The journal and the snapshots

## The data folder

| Path | What it is |
| :-- | :-- |
| `journal/2026-11.jsonl` | The events of a month, one on each line |
| `snapshots/` | Shortcuts, see below |
| `vessels.json` | The names of the vessels |
| `settings.json` | `snapshot_every`: after how many events a new snapshot is due, 250 unless it says otherwise |

## The journal

The scales, the graders and the clocks add their events to the file of the month. The numbers go up by one from the first event of
the first file to the last of the last. A last line that has no line break yet is still being written. The commands leave it
for the next time.

The journal alone is the truth. We only read it.

## Snapshots

Reading the events of a whole year takes too long for a command. So a command that had to read `snapshot_every` events or more
writes the state that it arrived at into `snapshots/`, and the next one starts from there and reads only what came after.
The three newest are kept.

A snapshot is a shortcut and nothing else. Every command prints the same whether it started from a snapshot, from another
one or from the first event.

What is in a snapshot is a matter of `fishhall/snapshots.py` alone. Each has the number of its format, and one with another
number than the code's `FORMAT` is passed over, as if it weren't there. That is how a new version gets rid of what an older one
has left in the data folder: nobody in the hall deletes files by hand.
