# Several parks on one connection

Author: Ragnhild Osei. For: release 3.2.0.

At OST-7 and OST-9 more parks go on the grid through connections that we have already. The operator's orders are for the connection, so from
now on Gridhand shares a limit out among the parks there. The rules for that are in `docs/sharing.md`. All of `docs/` was agreed on and merged
before this change, so the diff has code, data and tests only.

## What it does

- `src/share.ts` is new: it shares out what a connection may deliver, by rank and AC power.
- `src/sender.ts` is new. It has what `Dispatcher` did for its one park: the journal, the link, and the last set point that a park took. As there are more
  parks on one radio channel now, it leaves out a set point that the park has already. In the test park that took two thirds of the load off
  the channel.
- `Dispatcher` goes through all the parks of a connection. An answer can be `partly` now.
- The installed power and the status page are for all the parks of a connection.
- A counter for the screens in the office: `set_points_sent`.
- `data/parks.json` has the new parks, and each one has a `rank`.

## What it doesn't do

- `orders.ts`, `validate.ts`, `link.ts`, `journal.ts` and `report.ts` are as they were.

## Tried

- The tests are green. New: `tests/share.test.ts` and `tests/sender.test.ts`, and more in `tests/dispatcher.test.ts` and `tests/server.test.ts`.
- An order of 50 percent for two parks at the test stand, with both controllers on.

The code in the repository is the code with this change in it. `shared-limits.diff` shows what it changed.
