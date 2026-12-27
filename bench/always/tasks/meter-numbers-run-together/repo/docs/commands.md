# Commands

Each one is started with `node --experimental-strip-types src/cli.ts`. An error goes to standard error as one line that begins
with `tallybook:`, and the command ends with status 1.

## `import <inbox> <book>`

Reads every `.json` file of the folder in the order of their names and puts the readings into the book. If there is no book yet,
it makes one.

```
3 files, 9 readings, 4 meters in the book
```

## `list <book> [--places <file>]`

One line for each meter, from the lowest number to the highest: the number, the place, how many readings the book has, and the
last one. The place is `-` if the list of places doesn't have the meter.

```
20418833  Mill Barn, west wall  2 readings  last 2026-11-03T00:00:00Z  18250.114 kWh
```

## `show <book> <meter>`

The readings of one meter.

```
meter 20418833 behind RB-0093
2026-11-02T00:00:00Z     18236.900 kWh
2026-11-03T00:00:00Z     18250.114 kWh  read by hand
```

A meter that took another one's place says so in the first line: `meter 20418840 behind RB-0093, replaces 20377102`.
For a number that isn't in the book the command ends with `tallybook: no meter 20418834 in the book`.

## `monthly <book> <month> [--places <file>]`

What each meter counted in a month, as CSV, for the billing office: from its last reading at or before the start of the month
(or its first in the month, if there is none before) to its last one at or before the end. Months begin at midnight UTC.
A meter with fewer than two readings to work with is left out.

After a swap, the meter that is there now has one line, with what both counted in the month together, and the old one has
none.

```
meter;place;wh
20418833;Mill Barn, west wall;392114
```

## `silent <book> <hours> --now <time>`

The meters whose last reading is more than so many hours old, lowest number first, one number a line. A meter that has been
replaced isn't listed.
