# Lookout

Lookout reads the meter behind the transmitter of Radio Marram. When there is silence on air, it calls whoever is on duty, and it says what has to be kept of the
recording.

It is Node 22 without any packages.

```bash
node bin/lookout.js watch data/meter-2026-11-29.txt     # what would have been said on that day
node bin/lookout.js clip data/meter-2026-11-29.txt      # what to cut out of the recording
npm test
```

| Page | What it has |
| :-- | :-- |
| [docs/dead-air.md](docs/dead-air.md) | When the station counts as silent. |
| [docs/meters.md](docs/meters.md) | The meter's lines. |
| [docs/duty.md](docs/duty.md) | Who is called for what. |
| [docs/recordings.md](docs/recordings.md) | What is kept of a silence. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How we work on it. |
