# Tallybook

Tallybook keeps the readings of the electricity meters that Sallowfield Energy Co-operative looks after: some 2,300 meters on
farms, in village halls and at the co-operative's own solar roofs. Each night the gateways on site put a file with their
readings into a folder. Tallybook takes them into its book, and the billing office works from there.

Needs Node 22.6 or later and no packages.

```
node --experimental-strip-types src/cli.ts import samples/inbox book.json
node --experimental-strip-types src/cli.ts list book.json
node --experimental-strip-types src/cli.ts show book.json 20418833
node --experimental-strip-types src/cli.ts monthly book.json 2026-11
npm test
```

| Page | What it is about |
| :-- | :-- |
| [docs/gateway-files.md](docs/gateway-files.md) | The files that the gateways send, field by field |
| [docs/book.md](docs/book.md) | The book, and who else reads it |
| [docs/commands.md](docs/commands.md) | The commands and what they print |

| Folder | What it holds |
| :-- | :-- |
| `src/` | The code |
| `data/places.csv` | Where each meter hangs. The office keeps this list by hand |
| `samples/inbox/` | Files as the gateways sent them, for trying things out |
| `tests/` | The tests |
