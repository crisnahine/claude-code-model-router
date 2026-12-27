# Fishhall

The books of the Averness fish hall. Boats land their boxes here before dawn, buyers press for them at three clocks, and
by noon the hall is hosed down. What happens in between goes into a journal, and from the journal the office prints the
buyers' invoices, the vessels' statements and a few lists.

Python 3.9 and the standard library, nothing else.

```bash
python3 -m fishhall invoice B17 2026-W46
python3 -m fishhall statement AV-114 2026-W46
python3 -m fishhall day 2026-11-12
python3 -m unittest discover -s tests -t .
```

| Page | What it holds |
| :-- | :-- |
| [events.md](docs/events.md) | What is in the journal, and what each event does |
| [journal.md](docs/journal.md) | The files of the journal, and the snapshots beside it |
| [invoices.md](docs/invoices.md) | What a buyer pays, and for what |
| [statements.md](docs/statements.md) | What a vessel gets |
| [commands.md](docs/commands.md) | The commands of the office |

[CONTRIBUTING.md](CONTRIBUTING.md) is for whoever changes the code. `data/` is a copy of the hall's own data folder, taken
on 27 November 2026 in the middle of the auction.
