# Fleetbook

What the 36 hire bikes of Tarrow Moor Bikes did in the season of 2026, from 1 April to 31 October: each hire, and each
entry in the workshop's book. The files in `data/` are copies from the shop's computer, taken after the season.

    node bin/bike.js M-04        # everything about one bike, in the order in which it happened

| Where | What |
| :-- | :-- |
| `data/` | The files. [docs/files.md](docs/files.md) says what is in them and how to read them |
| `src/` | Reads them |
| `bin/bike.js` | Prints the life of a bike |

Node 22, no packages. `npm test` runs the tests.
