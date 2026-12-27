# stacks

The stock system of Ellerwick Libraries: four branches, their copies, loans and holds. Python 3.9 or newer and SQLite,
standard library only.

    python3 -m unittest discover -s tests -t .            run the tests
    python3 -m stacks --db try.db load samples/ellerwick.sql   make a database with some stock to try things on
    python3 -m stacks --db try.db weeding MIL --on 2026-11-30  what Millbrook can take off its shelves
    python3 -m stacks --help                              everything else

| Path | What it holds |
| :-- | :-- |
| `stacks/` | The package. `stacks/cli.py` has the commands, one module each for the rest |
| `stacks/schema/` | The database, one numbered SQL file per step. `db.connect` applies what a database doesn't have yet |
| `docs/` | How we work: [weeding](docs/weeding.md), [moves between branches](docs/moves.md), [holds](docs/holds.md), [loans](docs/loans.md) and the [tables](docs/tables.md) |
| `samples/ellerwick.sql` | A small part of our stock, with made-up readers |

The branches are Harbour Street (`HAR`), Millbrook (`MIL`), Oxley Green (`OXL`) and Station Road (`STA`).
