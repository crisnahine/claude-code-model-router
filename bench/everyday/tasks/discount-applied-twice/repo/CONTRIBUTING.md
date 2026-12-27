# How we change Orderdesk

## Before you start

The pages in `docs/` say how things are meant to be. The desk and the accounts office signed them, so when the code and a
page differ, it's the code that we change and not the page.

## Rules

1. **Python 3.9 and the standard library.** Nothing to install, on no machine.
2. **Money is whole cents.** Amounts are `int`, and only `orderdesk/money.py` rounds. No floats, not even for a moment.
3. **The form of the files in `data/` is fixed.** The program of the accounts office reads them every night, and it stops at
   a field that [docs/data-format.md](docs/data-format.md) doesn't have. So no field is added, renamed or dropped.
4. **`data/` is the desk's.** It is a copy of the live files. We don't correct orders in a commit; the desk does that itself
   and rings the customer.
5. **No order changes by itself.** What an order costs is what we told the customer. It only changes when somebody at the
   desk changes that order, never because the program was updated or another order was entered.
6. **Tests that are there stay as they are.** They run with `python3 -m unittest discover -s tests -t .` and must pass.
   New ones go in a new file in `tests/`.
7. **The desk reads [CHANGELOG.md](CHANGELOG.md).** Whatever they can notice gets a list item under "Next release", in words
   that somebody who sells coffee understands. Don't touch the items that are there.
