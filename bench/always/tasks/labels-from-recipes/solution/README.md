# larder

The recipe book of Wrenfield Bakeries: what goes into each product, what it costs, and what the bakers weigh out. Runs on
Node 22 without any package.

```
node bin/larder.js weigh PLU45 --pieces 40
node bin/larder.js cost PLU45
npm test
```

| Where | What |
| :-- | :-- |
| [docs/commands.md](docs/commands.md) | The commands and what they print |
| [docs/data.md](docs/data.md) | The files in `data/` |
| [docs/labels.md](docs/labels.md) | The rules for labels, agreed in December 2026 |
| `src/` | A file for each command, `book.js`, which reads the data, and `label/`, which makes the labels |
| `test/` | The tests. `helpers.js` runs commands on a data folder that a test has changed |

`src/main.js` is the way in, for the program and for the tests: `main(argv, io)` runs one command and returns the exit code.
Data can be changed by another program at any time, so nothing is kept from one command to the next.
