# storeroom

What the four bakeries of Brackenloaf have in their storerooms, what they order and what arrives. Node 22, no packages.

| Where | What |
| :-- | :-- |
| `src/api/` | The API that the tablets in the bakeries and the office use |
| `src/jobs/`, `bin/job.js` | The jobs of the night |
| `src/reorder/` | The orders that the program makes by itself |
| `src/store.js`, `src/migrations.js` | The records, and how old ones get the form of today |
| [docs/data.md](docs/data.md) | The records |
| [docs/ordering.md](docs/ordering.md) | How the nightly orders come about |
| [docs/suppliers.md](docs/suppliers.md) | What we have agreed with the suppliers |
| [docs/api.md](docs/api.md) | The routes and who may use them |
| [docs/operations.md](docs/operations.md) | How it runs |

`npm test` runs the tests.
