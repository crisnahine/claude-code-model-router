# Commands

`python3 -m loandesk [--db FILE] COMMAND ...`. Days are written 2027-01-31. A command that can't do what it was asked for says
why on the error output, ends with exit code 2 and changes nothing. All others end with 0. Columns are two spaces apart.

| Command | What it prints |
| :-- | :-- |
| `add-copy BARCODE KIND BRANCH TITLE` | `T1001 added` |
| `add-reader NUMBER NAME` | `R12 added` |
| `lend BARCODE READER --at BRANCH --on DAY` | `due 2027-02-01` |
| `renew BARCODE --on DAY` | `due 2027-02-19` |
| `return BARCODE --at BRANCH --on DAY` | `back on the shelf`, or `for R14 at SKE until 2027-02-12` if a hold is ready with it |
| `hold BARCODE READER --pickup BRANCH --on DAY` | `hold 7`, or `hold 7 ready until 2027-02-12` if the copy is in |
| `cancel-hold HOLD --on DAY` | `hold 7 cancelled` |
| `nightly DAY` | A line `hold 7 lapsed` for each one that lapses, by number |
| `close DAY REASON [--branch BRANCH]` | `closed on 2027-05-03, 4 loans moved`: how many got another day |
| `letters DAY` | `first  T1001  R12  Ivo Crannage  due 2027-02-01`, or `last` in place of `first`; by barcode |
| `overdue DAY` | `T1001  R12  Ivo Crannage  due 2027-02-01`; by the day, then the barcode |
| `loans READER` | `T1001  due 2027-02-01  A Title`, what the reader has now; by the day, then the barcode |
| `holds BRANCH` | `7  ready  T1001  R14  until 2027-02-12` or `8  waiting  T1002  R12`, the ones to pick up there; by number |
| `branches` | `HOL  Hollin Bank  Tue Wed Fri Sat` for each branch, by code |
| `stock` | `HOL  Hollin Bank  214`, the copies that belong to each branch, by code |
| `year YEAR` | `Hollin Bank  3120`, the loans that began at each branch in that year, by code |

`letters`, `overdue`, `loans` and `holds` print nothing when there is nothing to list.
