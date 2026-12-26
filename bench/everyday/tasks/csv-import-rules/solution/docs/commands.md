# Commands

`python3 -m tradebook --store FILE COMMAND`. Without `--store` it is the file in the variable `TRADEBOOK_STORE`, and without that
`customers.json` in the current folder.

| Command | What it does |
| :-- | :-- |
| `show REF` | One customer, field by field |
| `find TEXT` | Customers whose name, city, number or e-mail address has the text in it |
| `new-ref BRANCH` | The next customer number of an open branch |
| `close REF DATE` | Close an account |
| `import FILE` | Customers from a branch's file, with `--report FILE` and `--dry-run` |
| `export FILE` | All customers as CSV, for the invoicing program |
| `labels COUNTRY` | Address labels |
| `stats` | Customers by branch and by country |

A command ends with 0 when it worked and 1 when it didn't, with a line on stderr that says why. 2 is for a command that isn't
written right. The import has its own meanings for them ([error-report.md](error-report.md)).

Dates on the command line are like `2026-03-07`. `--today` before the command sets the date that counts as today, for tests and
for work on the last day of a month that gets done on the first of the next.
