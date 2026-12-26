# Oarlist

Oarlist is the register of the Merrow Water Rowing League: the members of its nine clubs, what they pay, and the cards
that open the boathouses. The league's office works with it on the command line. The clubs' secretaries use the
members' page of the league's site, which asks the small web service in `oarlist/web.py`.

It is plain Python (3.9 or later) with the standard library. The register is a CSV file.

```bash
python3 -m oarlist find thea gro
python3 -m oarlist show M0105
python3 -m oarlist list --club HAL
python3 -m oarlist gate-list --club HAL
python3 -m oarlist import data/incoming/2026-10-tolva.csv --club TOL --on 2026-10-12
python3 -m oarlist fees 2026 --club HAL
python3 -m oarlist squads 2026
python3 -m unittest discover -s tests -t .
```

Each command takes `--data DIR` for another data folder.

## Where to look

| Page | What it has |
| :-- | :-- |
| [CONTRIBUTING.md](CONTRIBUTING.md) | The rules for a change. Read it before you make one. |
| [docs/commands.md](docs/commands.md) | Each command, what it takes and prints. |
| [docs/search.md](docs/search.md) | How the search finds a member, for `find` and for the members' page. |
| [docs/cards.md](docs/cards.md) | The cards and the gates of the boathouses. |
| [docs/data-format.md](docs/data-format.md) | The files in `data/`. |
| [docs/import.md](docs/import.md) | How new members get into the register. |
| [docs/fees.md](docs/fees.md) | What a member pays for a year. |
| [docs/squads.md](docs/squads.md) | The age groups of the league's races. |
| [docs/web.md](docs/web.md) | The addresses of the web service. |
| [docs/decisions/](docs/decisions/) | Why things are as they are. |
