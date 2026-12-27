# The files in the data folder

| File | Written by | What is in it |
| :-- | :-- | :-- |
| `wards.json` | by hand | `id`, `name` and `cassetteFrom`, the time at which the ward changes its cassettes |
| `patients.json` | the wards | who is on which ward |
| `prescriptions.json` | the wards | see [prescriptions.md](prescriptions.md) |
| `articles.json` | by hand | what we stock |
| `batches.json` | `stock.js` | see [stock.md](stock.md) |
| `movements.json` | `stock.js` | see [stock.md](stock.md) |

All of them are lists of objects.

## Patients

`id`, `name`, `ward`, `bed`, and two lists of times, `away` (on leave, or in another house for the day) and `fasting` (nothing
by mouth, before an operation for example). Each entry has `from` and `to`. It holds from the moment `from` on, that moment
included, and is over at `to`. A `to` of `null` means that nobody knows yet when it ends.

## Articles

- `id` and `name`,
- `substance`, `form` (`tablet`, `capsule`, `patch`, `suppository` or `ampoule`) and `strength`, the amount in one piece. For a
  substance and a form there is at most one article of each strength,
- `halves`: whether a piece can be cut in two,
- `keep`: `shelf`, `cold` (in the fridge) or `safe` (locked away, every piece signed for). It is the same for all articles of a
  substance and form,
- `reserve`: how many pieces stay here for emergencies.

## Amounts and times

Amounts are in mg, with three decimals at most, and that is true for half a piece as well.

A day is `YYYY-MM-DD` and a time `YYYY-MM-DDTHH:MM`, on the clock on the wall and with no zone. The two nights in which the clocks
change are planned by hand, so the program takes every day for 24 hours.
