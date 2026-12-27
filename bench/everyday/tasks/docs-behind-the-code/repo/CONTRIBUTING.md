# Contributing

Thanks for helping. Small changes can go straight to a pull request. For a new option or a new command, open an issue
first, since both stay for years.

## Running the tests

```bash
python3 -m unittest discover tests
python3 -m skerry check packaging/skerry.ini
```

There is nothing to install. A test never touches the network, and one that needs a time passes `now` in milliseconds.

## Code

- Python 3.9, the standard library alone, lines of up to 120 characters.
- Durations are whole milliseconds and sizes are whole bytes, from the moment that the config file is read.
- A comment says why. A name says what.
- An option is one entry in `skerry/options.py`. If its bounds depend on something else, the check goes into the module
  that uses it, and `skerry/config.py` calls it.
- A new name for an option goes into `skerry/legacy.py` with the release, and so does an option that is taken out.

## Changelog

`CHANGELOG.md` is for people who upgrade. Say what they will notice, in a sentence. Changes that few would notice are
left out, so it is no full record of what changed.

## Writing the options page

`docs/options.md` lists every option of the config file, and people copy from it. Where the page and the code differ,
the code is right.

**The parts of the page, from top to bottom**

1. The line under the title reads `For Skerry X.Y.`, with the first two parts of the version in `skerry/__init__.py`.
2. Each group of options has a heading with the group's name, a paragraph, and one table. The groups, and the options in
   each, stand in the order of `skerry/options.py`. An option that is marked `hidden` there is for our own tests and
   never goes on the page.
3. "Old names" has one row for each name in `skerry/legacy.py`, and no others: the old name, the name of today or
   `removed`, and the release of the change. An old name stands in this table and nowhere else on the page.
4. The sample must pass `python3 -m skerry check --strict`. Keep what it sets: an option with a new name gets that name,
   and a removed one is taken out.

**The columns of a group's table**

- **Option:** the full name, such as `cache.path`.
- **Type:** the word for its class in `skerry/kinds.py`:

  | Class | Word |
  | :-- | :-- |
  | `Count`, `Port` | number |
  | `Size` | size |
  | `Duration` | duration |
  | `Switch` | yes/no |
  | `Choice` | choice |
  | `Text` | text |
  | `Path` | path |
  | `Networks` | list |

- **Default:** what Skerry runs with when the config file leaves the option out. Write `none` if it then stays unset or
  is an empty list. Write `derived` if Skerry takes it from the machine or from another option. The last column then has
  the whole rule: what it is taken from, with the numbers of the calculation, or the other option's full name.
- **Limits:** what Skerry accepts at start, whichever file checks it. Both ends are values that it accepts. The forms
  are `LOW to HIGH`, `at least LOW` and `one of: A, B, C`. Write `none` where every value of the type will do. A check
  that compares two options is a limit of the one that its message starts with: write the other one's name in place of
  the number, as in `1 to server.max_clients`. The other one keeps its own numbers.
- **Takes effect:** `reload` if `skerry reload` is enough, and `restart` if it isn't.
- **What it does:** a sentence or two in your own words. If a number is a percentage, say so here and give the full name
  of the option that it is a percentage of.

**Values** are written as somebody would type them in the config file. A size or a duration takes the largest unit that
gives a whole number, with no space before it: `90s`, `15m`, `512MiB`. Zero is `0`, without a unit. The items of a list
have a comma and a space between them.

**The paragraphs** say what a group is for. They name options and leave their values to the table.
