# uplink

Our ground station has one transmitter for all satellites, and the permit lets it be on the air for 600 seconds a day. The
programs of the missions run side by side on the station's computer. Before one of them transmits, it asks `uplink` for the
seconds, and `uplink` keeps the book.

    node bin/uplink.js --book examples/book day 2026-12-03

It needs Node 22 and nothing else. `npm test` runs the tests.

| Where | What |
| :-- | :-- |
| `docs/commands.md` | The commands, and what they print |
| `docs/promises.md` | What the programs of the missions rely on |
| `docs/files.md` | The files of a book as they are today |
| `lib/` | The program |
| `examples/book/` | A small book to try things with |
| `support/` | What went wrong in December |

The programs of the missions are written in Node as well. They don't start `bin/uplink.js` but call `main` from `lib/cli.js`
in their own process, which goes on living after that.
