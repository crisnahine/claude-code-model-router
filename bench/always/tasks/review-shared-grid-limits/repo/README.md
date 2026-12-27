# Gridhand

When a power line is too full, the grid operator orders the solar parks behind it to deliver less. Gridhand takes these orders for
the parks of Ostermead Solar, works out what each park may deliver, tells the controllers in the parks, and answers the operator. At
the end of a month it adds up the energy that was lost, for which the operator pays.

Needs Node 22.6 or later and no packages.

```
node --experimental-strip-types src/cli.ts serve
node --experimental-strip-types src/cli.ts report 2026-11
npm test
```

## Documents

Each rule has a code of its own, such as ORD-3. Where the code and a document differ, the document is right.

| Page | What it is about |
| :-- | :-- |
| [docs/orders.md](docs/orders.md) | What an order says, and which one counts |
| [docs/sharing.md](docs/sharing.md) | How a limit is shared out among the parks at one connection |
| [docs/sending.md](docs/sending.md) | The way of a set point to the park |
| [docs/answers.md](docs/answers.md) | What the operator gets back, and the status page |
| [docs/lost-energy.md](docs/lost-energy.md) | The monthly report |
| [docs/operations.md](docs/operations.md) | The process, its settings, metrics and alarms |
| [docs/parks.md](docs/parks.md) | `data/parks.json`, field by field |

## Code

| File | What it does |
| :-- | :-- |
| `src/server.ts` | Takes the orders over HTTP, answers them, and has the status page |
| `src/orders.ts`, `src/validate.ts` | The orders that we know, and what a proper one looks like |
| `src/dispatcher.ts` | Brings the parks in line with the orders, in rounds |
| `src/share.ts` | Shares out a limit (new, see `change/`) |
| `src/sender.ts` | Sends one set point to one park (new, see `change/`) |
| `src/link.ts` | Talks to the controllers |
| `src/journal.ts` | The journal of all set points |
| `src/report.ts` | The monthly report of lost energy |
| `src/parks.ts` | The parks and connections |
| `change/` | The change under review: what its author says about it, and the diff |
