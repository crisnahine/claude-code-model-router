# loandesk

The loan desk of the Tarnbeck Libraries: who has what, when it is due back, and what is set aside for whom. Python 3.9 or
newer and SQLite, standard library only.

    python3 -m unittest discover -s tests -t .    run the tests
    python3 -m loandesk --help                    the commands
    python3 -m loandesk --db try.db branches      make a new database and look at the branches

| Path | What it holds |
| :-- | :-- |
| `loandesk/` | The package. `cli.py` has the commands, and the rules are in one module each |
| `loandesk/schema/` | The database, one numbered SQL file per step. `db.connect` runs what a database hasn't had yet, so the databases at the desks bring themselves up to date with the first command after a release. A file that is out is never changed again |
| `docs/loans.md`, `docs/holds.md`, `docs/letters.md`, `docs/closing-days.md` | The rules for the branches |
| `docs/commands.md` | What each command takes and prints |
| `docs/mobile-library.md` | The van and its stops, from January 2027. Not built yet |

The desks read what the commands print with scripts of their own, so the output is as fixed as the rules.
