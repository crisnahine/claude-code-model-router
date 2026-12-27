# What the saver promises

`Saver(archive, delay=3.0, slots=4)` is made in a running event loop. `archive` is what [archive.md](archive.md) describes.
It has three methods:

- `change(candidate, item, text)` takes a new text for one item. It is a plain function and returns at once.
- `await hand_in(candidate)` closes the candidate's sheet, and returns the number of its items when the archive has it.
- `await close()` closes all sheets, and returns when the archive has everything.

All times below are in seconds by the clock of the event loop, and a tenth of a second more or less doesn't matter. The
saver waits with what asyncio offers and starts no threads. It doesn't go round in circles to see whether something has
changed.

## 1. Whole sheets

A save gets the whole sheet as it is when the save starts: every item that was changed so far, with its last text. This
dict belongs to the archive from then on. Nothing that happens later changes it.

## 2. When a sheet is saved

A change is *unsaved* until a save that has it has succeeded. A sheet with unsaved changes that no running save has is
*due* `delay` seconds after the oldest of those changes was made. Later changes don't put that off.

A save starts as soon as the sheet is due, the save before it for the same candidate is over, and a slot is free.

- There are never two saves for one candidate at the same time.
- There are never more than `slots` saves at the same time, over all candidates.
- If more sheets wait for a slot than are free, the one that has waited longest goes first. A sheet waits for a slot from
  the moment when only the slot is missing.
- A sheet without unsaved changes isn't saved.

## 3. When the archive is busy

After `ArchiveBusy` the sheet is due again 1 second later. If it is busy again, it is due 2 seconds after that, then 4, then
8, and from then on 8 seconds after each failure, until a save for this candidate succeeds. The next trouble begins with 1
second again.

Nothing changes these pauses: no change, no `hand_in` and no `close`. A sheet needs no slot while it pauses, and others
use it.

## 4. Handing in

From the call of `hand_in` on, `change` raises `SheetClosed` for this candidate and changes nothing. If the sheet has
unsaved changes that no running save has, it is due at once, unless it pauses (section 3).

`hand_in` returns as soon as all changes of the candidate are saved, and never before. If they are already, it returns at
once. Without any change there is nothing to save, and it returns 0.

It can be called any number of times for one candidate, also while another call is waiting, and also during and after
`close`. Each call returns by the same rule.

## 5. When a tablet goes away

A task that waits in `hand_in` can be cancelled at any moment. That task ends at once. For everything else it is as if it
hadn't been cancelled: the sheet stays closed and is saved, as section 2 says, and other calls return as they would have.

## 6. Closing

From the call of `close` on, `change` raises `SheetClosed` for everybody. Every sheet with unsaved changes that no running
save has is due at once, unless it pauses. `close` returns as soon as all changes of all candidates are saved, and then the
saver has no task left. It can be called again, like `hand_in`.
