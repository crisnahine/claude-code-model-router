# Commands

Each is started with `node --experimental-strip-types src/cli.ts`. An error goes to standard error as one line that begins with
`loadbook:`, and the command ends with status 1. All output is made of cells split by semicolons.

A *value* is what a gateway sent without the flag `doubtful`. A quarter hour without a value is *missing*.

## `day <folder> <point> <date>`

One line for each quarter hour of the day: the clock time, the watt-hours, and a mark. The mark is empty for a value, `?` for a
doubtful one, and `-` where nothing came, with no number then.

```
00:00;1250;
00:15;1310;?
00:30;;-
```

## `month <folder> <month>`

First the names of the columns, then one line for each point: the sum of its values in kilowatt-hours with three decimals, and how
many quarter hours of the month are missing.

```
point;kwh;missing
QM-104;3650.121;14
```

## `gaps <folder> <month>`

One line for each gap that begins in the month: the point, the first quarter hour that is missing, and how many are. A gap is an
unbroken run of missing quarter hours, with a value before it and a value after it. It can go on into the next month. What is missing
before the first value of a point or after its last isn't a gap.

```
QM-104;2026-10-07T09:15:00Z;14
```

## `export <folder> <point> <month>`

The file for the grid operator: first the names of the columns, then one line for each quarter hour of the month, with `W` for a value
and `F` for a missing one, which has no number.

```
start;wh;status
2026-09-30T22:00:00Z;1250;W
2026-09-30T22:15:00Z;;F
```

## `peak <folder> <month>`

One line for each point: its highest value of the month, and the quarter hour in which it was. If it was reached more than once, the
first time counts. A point without a value in the month is left out.

## `compare <folder> <month>`

For each point with a check meter: how many quarter hours of the month have a value on both, and the sums of both over these in
watt-hours.

## `take <folder> <file>`

Puts a file from a gateway into `profiles/`. Its columns are `point;start;wh;flag`. If there is a row for the same quarter hour
already, the new one takes its place. Prints how many rows it took and for how many points.
