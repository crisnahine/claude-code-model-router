# strongroom

Keeps the scans of the Wexholme Library archive: takes them in, puts a second copy on the mirror, hands them out to the
reading room, and takes them back out where the law says so. Python 3.9 and SQLite, standard library only.

    python3 -m unittest discover -s tests -t .   # all tests
    python3 -m strongroom.admin --help           # what the archivists do from a shell
    python3 -m strongroom.admin night            # the nightly jobs, which cron starts at 22:00

| Folder | What is in it |
| :-- | :-- |
| `strongroom/` | Items and their scans, the files, taking in, handing out, withdrawing, mails and the monthly report |
| `strongroom/checks/` | The checks of the stored copies, and the repair of damaged ones |
| `strongroom/jobs/` | What runs at night |
| `strongroom/migrations/` | The database, step by step |
| `docs/` | How the parts are meant to work |

Read the [store](docs/store.md) and the [conventions](docs/conventions.md) first. Then there are [access](docs/access.md),
[withdrawals](docs/withdrawals.md), the [checks](docs/checks.md), and [operations](docs/operations.md) for whoever looks
after the nights.
