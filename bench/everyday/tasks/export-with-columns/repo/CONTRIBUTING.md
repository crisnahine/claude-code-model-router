# Working on shedbook

Five people look after this program in their spare time, and none of them remembers what the others did last spring. So
we keep to a few rules.

## In general

- Python 3.9 and the standard library, nothing to install. The computer in the shed is old and often offline.
- Lines of Python have at most 120 characters.
- Other programs read what we print: the council's spreadsheet, the nightly job in `scripts/`, the sheet in the shed. So
  output that exists stays as it is, byte for byte, unless the change is about that output.
- Money is in whole pence and dates are `datetime.date` until the moment we print them.

## A new option

An option isn't done when the code works. It needs all of these:

1. **Help.** The help text begins with a small letter and has no full stop at the end. It closes with the default in
   brackets: `(default: csv)`.
2. **[docs/commands.md](docs/commands.md).** The option gets a row in the table of its command. The rows are in
   alphabetical order. The left cell has the option and the name of its value, as `--help` shows them. The right cell is
   the help text, word for word.
3. **Completion.** Its command's list in `completions/shedbook.bash` has it.
4. **[CHANGELOG.md](CHANGELOG.md).** One item under "Added" in the part "Unreleased", which names the command and the
   option. Make the heading "Added" if that part has none yet, and leave the items of the others as they are.
5. **Tests.** They are in a file of their own, `tests/test_<command>_<option>.py`, and at least one of them fails
   without the option.

## Values of options

- A list is one value with commas: `--category drills,ladders`. Spaces around a name don't count, and neither do
  capitals: ` Drills` is `drills`. What we print has our own spelling, whatever was typed.
- In a list, a name that we don't have is a mistake. So is an empty name, as in `drills,,saws` or at the end of
  `drills,`, and a name that is there twice.
- After a mistake in a value, the command ends with exit code 2. It says on stderr which name is wrong and, for a name
  that we don't have, which ones there are. Nothing goes to stdout.
- A command looks at all its values before it writes. After a mistake, a file that was there is as it was, and there is
  no new one.

## Private columns

Columns that are marked `private` in `shedbook/columns.py` hold what people told us about themselves. We promised them
that it stays in the shed ([docs/privacy.md](docs/privacy.md)). So these columns come out with `--private` alone, and no
other option lets them out by itself. A command that is asked for one by its name, without `--private`, treats that as a
mistake in the value and says that it takes `--private`.

## Releases

Nadia makes them, about four a year. She renames "Unreleased" in the changelog and raises `__version__`, so leave both to
her.
