# Hutbook

The program behind the four hire huts of Selwick Shore Bikes: harbour, dunes, station and mill. Each hut runs its own
copy, with its own settings.

Something happens at a hut, such as a bike that comes back, and the program emits an event for it. The parts of the
program listen to events and do their piece: the desk closes the hire, the money part adds a fee, the workshop opens a
ticket. No part knows the others.

| Where | What |
| :-- | :-- |
| `src/bus.js` | The events, and who is called for them |
| `src/hut.js` | Opens a hut: reads its settings and starts its parts |
| `src/desk.js` | What the people at the desk do: a hire, a return |
| `src/parts/` | The parts |
| `config/parts.json` | The parts that all huts start |
| `config/huts/` | What is different at a hut |
| `data/` | Hires, bikes and stock, as of noon on 10 October 2026 |
| `docs/parts.md` | How to write a part |

Node 22, no packages. `npm test` runs the tests.
