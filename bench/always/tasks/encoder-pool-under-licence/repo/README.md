# Gantry

Gantry sends what Pellworth Radio broadcasts to our partners while it is on air, and at night it makes the files of the day's
recordings for the listen-again page. Both need the encoder box in the machine room.

It is Node 22 without any packages, and one process on one machine.

```bash
node bin/gantry.js serve config/gantry.json          # the relays, and the night's work at 01:30
node bin/gantry.js files config/gantry.json 2026-12-07   # the files of one day, by hand
npm test
```

| Page | What it has |
| :-- | :-- |
| [docs/architecture.md](docs/architecture.md) | The parts, and how a test or a simulation puts them together. |
| [docs/box.md](docs/box.md) | The encoder box, from its manual and from what we have seen. |
| [docs/encoder-pool.md](docs/encoder-pool.md) | How its sessions are shared out. Agreed on 1 December, not built yet. |
| [docs/relays.md](docs/relays.md) | Live programmes on their way to a partner. |
| [docs/files.md](docs/files.md) | The files of a recording. |
| [docs/settings.md](docs/settings.md) | `config/gantry.json`. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How we work on it. |
