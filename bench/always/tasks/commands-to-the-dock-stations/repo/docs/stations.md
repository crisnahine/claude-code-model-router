# The stations

A controller is a small and patient machine with one thread. The gateway holds a few lines to all of them together.

| Command | What it does | Answer |
| :-- | :-- | :-- |
| `{ do: 'state' }` | Changes nothing, only asks | `{ docks: ['B-0412', null, …] }`, the bike in each dock |
| `{ do: 'release', dock }` | Unlocks the bike in a dock | `{ bike }` |
| `{ do: 'secure', dock }` | Locks the bike that was just pushed in | `{ bike }` |
| `{ do: 'light', dock, colour }` | The lamp over a dock: `off`, `green` or `red` | `{}` |

- **It does one thing at a time.** A second command that comes while it's still at the first is lost, and sometimes the
  first one with it.
- **It can be busy with itself**, when a bike is pushed in or it saves its log. Then it answers at once that it's busy,
  and has done nothing. `link.send()` rejects with an error that has the `code` `BUSY`. A second later it's mostly over.
- **It can take its time.** An unlocked bike that nobody pulls out holds a station up for half a minute. The command is
  still at work there, even when nobody waits for the answer any more. Only when `link.send()` has settled is the
  station ready for the next one, and the line free.
