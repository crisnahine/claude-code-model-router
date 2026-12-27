# Substitute values

A gateway that is offline leaves a gap, and the grid operator wants a number for each quarter hour. This is what we agreed on with
him for the numbers that we put there. It holds from October 2026 on.

`value`, `missing` and `gap` mean what they mean in [Commands](commands.md). So a doubtful value is as good as none: it is replaced,
and nothing is worked out from it.

## 1. The command

`fill <folder> <month>` works out substitutes for the gaps that begin in the month, each gap as a whole, also where it goes on into the
next month. It works from values and registers alone. Substitutes are never used to work out others.

It prints one line for each of these gaps, in the order of `gaps`: point, first quarter hour, number of quarter hours, and the outcome.
The last line counts them.

```
QM-104;2026-10-07T09:15:00Z;14;days+register
QM-104;2026-10-19T03:00:00Z;700;open: too long
2 gaps, 1 filled, 1 open
```

The outcome is one of `check`, `line`, `line+register`, `days`, `days+register`, `open: too long`, `open: no comparison days` and
`open: register conflict`.

With `--dry-run` it prints the same and writes nothing.

## 2. The way to fill a gap

The first of these that fits is taken for the whole gap.

1. **`check`**: the point has a check meter, and that one has a value for every quarter hour of the gap. The substitutes are these
   values.
2. **`line`**: the gap has at most 8 quarter hours. The substitutes lie on a straight line between the value before the gap and the
   value after it, with equal steps: for one quarter hour between 100 and 200 that is 150, and for three between 100 and 200 it is 125,
   150 and 175.
3. **`days`**: the gap has at most 672 quarter hours. Each substitute is the mean of the values at the same clock time on earlier days,
   see section 3.
4. A longer gap stays open: `open: too long`.

## 3. Comparison days

The comparison days are picked for each quarter hour of the gap on its own.

- Start with the day before the one on which the gap begins, and go back day by day, to the 28th day before the one on which the gap
  begins and no further.
- For a `solar` point every day will do. For a `load` point only days of the same kind as the day of the quarter hour will do. There are
  three kinds: Monday to Friday, Saturday, and Sunday. A public holiday counts as a Sunday, whatever day of the week it is.
- Pass over days that have no value at the clock time of the quarter hour.
- Take the first four such days for a `load` point, and the first five for a `solar` point. If there are fewer, take all
  there are: two are enough.

If there are fewer than two for any quarter hour of the gap, the whole gap stays open: `open: no comparison days`.

On the day in October when clock times come twice, the first time is the one that is compared with. A quarter hour of a gap that lies in the
second time is worked out like the one in the first.

## 4. Fitting to the register

The register knows what flowed during the gap. This is for `line` and `days`; what comes from a check meter is taken as it is.

- Take the last reading at or before the beginning of the gap, and the first one at or after its end. If one of them doesn't exist, or
  if anything but this gap is missing between the two, the register is of no use, and the substitutes stay as they are.
- The energy of the gap is the difference of the two readings, less all the values between them.
- If that is less than zero, something is wrong with the meter. The gap stays open: `open: register conflict`.
- Otherwise the substitutes are all multiplied by the same number, so that their sum is the energy of the gap. If all of them are zero and the
  energy isn't, it is spread evenly over the gap.
- The outcome then has `+register` at its end, also if this changed nothing.

## 5. Whole watt-hours

Fractions are kept exact until the very end; then substitutes become whole watt-hours.

- Without a register each one is rounded for itself, and a half goes up.
- With a register each one is rounded down. The watt-hours that are then missing from the energy of the gap go one each to the
  substitutes that lost the most by it, and where two lost the same, to the earlier one first.

## 6. What is kept

`substitutes/<point>.csv` has one row for each substitute in the order of time: `start;wh;method`, with the outcome of the gap as the method.
A point without any has no file, or one with nothing but the names of the columns.

- `fill` puts what it worked out now in the place of whatever the file had for the quarter hours of these gaps. If a gap stays open, the
  file has nothing for it.
- What the file has for the quarter hours of gaps that begin in other months stays there.
- No quarter hour ever has both a value and a substitute. `take` drops the substitute as soon as a value comes for its quarter hour, and
  leaves the others of the gap until the next `fill`. A doubtful value drops nothing. Should `fill` find a substitute where there is a
  value, it drops it, in whatever month.

## 7. Who shows them

| Command | What changes |
| :-- | :-- |
| `day` | A quarter hour with a substitute shows it, with the mark `s`, also if there is a doubtful value |
| `month` | The sum has the substitutes in it. `missing` counts the quarter hours that have neither a value nor a substitute. There are two more columns at the end: `substitutes`, how many there are in the month, and `share`, how many percent of all the quarter hours of the month that is, with one decimal, a half going up |
| `export` | A quarter hour with a substitute has it, with the status `E` |
| `gaps`, `peak`, `compare` | Nothing. They are about what the gateways sent |

```
point;kwh;missing;substitutes;share
QM-104;3671.840;0;14;0.5
```
