# Coldroom

The stock program of Pellworth Cold Store: 2,400 pallet places at minus 22 degrees, goods of some thirty food makers, and lorries that leave between four and nine in the morning.

The program is Python 3.9 with SQLite and has no other needs. The two desks, the scanners' server and the night jobs each run it on the same database file, each with a connection of its own.

```bash
python3 -m coldroom --db try.db migrate
python3 -m coldroom --db try.db --help
python3 -m unittest discover -s tests -t .
```

| Where | What |
| :-- | :-- |
| `docs/lots.md` | Lots, expiry dates and holds |
| `docs/orders.md` | Orders: reserving, picking, cancelling, sending |
| `docs/jobs.md` | The night jobs and the reports |
| `docs/database.md` | The tables and how they change |
| `coldroom/` | The program |
| `migrations/` | The tables, one file for each step |

Every rule in `docs/` has a number, like O2, so that we can point at it.
