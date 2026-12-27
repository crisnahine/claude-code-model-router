# Prescriptions

A prescription has an `id`, a `patient`, a `substance` and a `form`, `critical` (true for what must not be left out), a `schedule`,
`start`, `stop`, `pauses`, and either a `dose` or `steps`.

## When a dose is due

`schedule.kind` says how the times are made:

| Kind | Doses |
| :-- | :-- |
| `daily` | every day at each of `times` |
| `every-days` | at each of `times`, on the day of `start` and then on every `days`th day after it. With `days` 2 that is every other day |
| `weekdays` | at each of `times`, on the days in `weekdays` (`mon` to `sun`) |
| `interval` | the first at `start`, and then one every `hours` hours |
| `as-needed` | none. The patient asks for it |

`start` and `stop` are times. A dose is due when its time is at `start` or later, and before `stop`. `stop` is `null` when the end is
open. With `every-days` it is always the day of `start` that the days are counted from, even if its own times were over by then.

`pauses` are entries with `from` and `to`, as in [data.md](data.md). The schedule goes on underneath: a pause drops the doses that
fall into it and moves none.

## How much it is

`dose` is the same amount every time. `steps` are for a dose that goes up or down: each has `days` and `dose`. The first step holds on
the day of `start` and the days after it, as many calendar days as it says, then the next one takes over at midnight. When the
last step is over, so is the prescription, even when `stop` is later or `null`. A `stop` before that ends it all the same.
