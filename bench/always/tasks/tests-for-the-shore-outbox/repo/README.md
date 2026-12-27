# shorelink

Hands what our weather buoys measure to the weather office. The receiver writes a line for each reading, a watch follows each buoy,
and all watches put their readings into one outbox, which sends them to the office in batches.

| Where | What |
| :-- | :-- |
| `lib/station.js` | Puts the parts together |
| `lib/watch.js` | One for each buoy: takes its readings, and tells when it's silent |
| `lib/outbox.js` | The outbox, see `docs/outbox.md` |
| `lib/office.js` | A request to the weather office, see `docs/office.md` |
| `lib/readings.js` | Reads the lines of the receiver |

It needs Node 22 and no packages. `npm test` runs all tests.
