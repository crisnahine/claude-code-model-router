# Commands

`python3 -m shedbook COMMAND`, with these options before the command:

| Option | What it does |
| :-- | :-- |
| `--data DIR` | the folder with the books (default: data) |
| `--today DATE` | the day to count from (default: the day it is) |

Dates are written as 2026-04-18. A list of names is written with commas: `drills,ladders`.

A command ends with exit code 0 when it did its work, 1 when the books don't allow it (there is no such item, the item is
out) and 2 when something on the command line is wrong. What went wrong is on stderr.

## back

`back ITEM` books an item back in, says on which shelf it belongs and what the member owes when it is late.

| Option | What it does |
| :-- | :-- |
| `--waive` | ask no fee, whatever the rules say (default: no) |

## export

`export TABLE` writes out all items, members or loans, for a spreadsheet or another program. The rows are in the order of
their numbers. In CSV the first line has the names of the columns. JSON is one object: `table`, `count` and `rows`, which
is a list with one object for each row. In text, a cell of more than 30 characters is cut and the last line counts the
rows.

With `--columns`, the names are those in the first line of the CSV file. A private column takes `--private` too, or the
command refuses it.

| Option | What it does |
| :-- | :-- |
| `--columns NAMES` | only these columns, in this order, separated by commas (default: all) |
| `--format FORMAT` | how to write it: csv, json or text (default: csv) |
| `--out FILE` | the file to write to (default: the screen) |
| `--private` | put in what people told us about themselves too (default: no) |
| `--since DATE` | only loans made on this day or later (default: all) |

## items

`items` lists what we have, broken things included.

| Option | What it does |
| :-- | :-- |
| `--category NAMES` | only items of these categories, separated by commas (default: all) |
| `--free` | only items that can be lent now (default: no) |

## late

`late` lists the loans that should be back by now, the latest first.

| Option | What it does |
| :-- | :-- |
| `--kind NAMES` | only loans to members of these kinds, separated by commas (default: all) |
| `--private` | show the names of the members too (default: no) |

## lend

`lend ITEM MEMBER` lends an item. It says when the item has to be back and which deposit to take. The day to come back is
always a day when the desk is open. It refuses an item that is out or broken, and a member who has the most items already.

| Option | What it does |
| :-- | :-- |
| `--days N` | how long it is lent for, at most 28 days (default: 7) |

## members

`members` lists the members with the number of things they have now, and all their fees so far.

| Option | What it does |
| :-- | :-- |
| `--kind NAMES` | only members of these kinds, separated by commas (default: all) |
| `--private` | show what members told us about themselves too (default: no) |

## report

`report` prints the sheet that hangs in the shed: what is due this week, and what is late.

| Option | What it does |
| :-- | :-- |
| `--private` | show the names of the members too (default: no) |

## stats

`stats` prints how much was lent in a year, by category and by month, and the items lent most.

| Option | What it does |
| :-- | :-- |
| `--top N` | how many of the items lent most to name (default: 5) |
| `--year YEAR` | the year to count (default: this one) |
