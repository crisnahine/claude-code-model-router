# Loadbook

Loadbook holds the load profiles of Quillmere Grid Services: for each metering point one value for each quarter hour, as its
gateway sent it. The office looks at days and months with it, and each month it writes the files for the grid operator.

Needs Node 22.6 or later and no packages.

```
node --experimental-strip-types src/cli.ts month data 2026-10
node --experimental-strip-types src/cli.ts day data QM-104 2026-10-06
node --experimental-strip-types src/cli.ts gaps data 2026-10
npm test
```

| Page | What it is about |
| :-- | :-- |
| [docs/data-folder.md](docs/data-folder.md) | The files of a data folder |
| [docs/clock.md](docs/clock.md) | Quarter hours, days and months, and the two days when the clocks change |
| [docs/commands.md](docs/commands.md) | The commands as they are today |
| [docs/substitute-values.md](docs/substitute-values.md) | What we agreed on with the grid operator for the gaps. Not built yet |

`data/` is a small data folder for trying things out. The office has others, of the same form.
