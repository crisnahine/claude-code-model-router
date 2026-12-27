# Hub desk

The program of the desk at Dunmarrow, where containers change from one goods train to another. We call them boxes. Some two hundred come in on a working day, wait a few hours in the yard, and leave for eleven places.

Python 3.9 or later, nothing else.

```bash
python3 -m hub --file data/tuesday.json --now 2026-11-03T12:00 trains
python3 -m hub --file data/tuesday.json --now 2026-11-03T12:00 boxes D411
python3 -m hub --file data/tuesday.json --now 2026-11-03T12:00 journal
python3 -m unittest discover -s tests -t .
```

Without `--now` the clock of the computer counts. `data/tuesday.json` is a made-up afternoon to try things on. Copy it first when a command writes.

| Page | What is in it |
| :-- | :-- |
| [docs/hub.md](docs/hub.md) | How the hub works: ready, closing, room, dangerous goods, groups |
| [docs/data.md](docs/data.md) | The file |
| [docs/commands.md](docs/commands.md) | The commands |
| [docs/journal.md](docs/journal.md) | The journal and the notices to customers |
| [docs/missed-connections.md](docs/missed-connections.md) | What happens when an arrival is late or a train is cancelled. Agreed, not built yet |
