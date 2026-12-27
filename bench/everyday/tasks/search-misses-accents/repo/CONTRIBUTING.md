# Changing Oarlist

Two people look after Oarlist, both beside another job. These rules keep it small and keep us out of trouble.

## The code

- Python 3.9 and the standard library, nothing else. The office's computer has no way to install packages.
- `oarlist/cli.py` and `oarlist/web.py` only read what comes in and write what goes out. What the register does is in the
  modules behind them, so that the command line and the site always give the same answer.
- Lines have about 120 characters at most. A docstring says what a function gives back, not how.

## What must stay as it is

- **The files in `data/`.** They are a copy of the live register. A change to the code never comes with a change to them.
- **Card codes.** They're printed on plastic. Whatever you change, `oarlist` has to give every member the same card code
  as before, for any surname. [docs/cards.md](docs/cards.md) says why.
- **Member numbers.** A number is given out once and never again, not even after somebody left.
- **The tests that are there.** Leave them unchanged and passing. New tests go in new files.

## The pages in docs/

The pages were agreed with the clubs. Where the code does something else, the code is wrong, so a fix leaves the pages as
they are. If you think that a page is wrong, ask the office first.

## The changelog

Each change that somebody outside this repository can notice gets an entry in [CHANGELOG.md](CHANGELOG.md), at the end of
the list under "Unreleased". An entry is one list item that starts with `Added:`, `Changed:` or `Fixed:` and says in a
sentence what is different for the people who use it. `Fixed:` is for what didn't work as its page says, `Changed:` for
what works in another way from now on, and `Added:` for what is new. Entries that are there already stay.
