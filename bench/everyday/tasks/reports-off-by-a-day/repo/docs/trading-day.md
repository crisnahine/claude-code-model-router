# The trading day

A branch counts its money once a day, after the last guest. So its figures go by trading day, and in most branches that
doesn't start at midnight.

## When a day starts

Each branch has a **start time**, such as 04:00. It is in `data/branches.json`, under `day_starts`.

The trading day of a date starts on that date, at the first moment at which the branch's clock shows the start time or
a later time. It ends at the moment at which the trading day of the next date starts. There is no gap between two days
and no overlap.

The branch's clock is the legal time of the branch's `zone`, so it is changed when the law there changes it:

- When the clock skips the start time, the trading day starts at the moment of the change.
- When the clock shows the start time twice, the trading day starts at the first of the two. All that follows is in the
  new day, also while the clock shows the time before the start time once more.

## Which day an order is in

An order is in the trading day that is running when it is placed. One that is placed at the very moment a day starts is
in that new day. It makes no difference whether it came from the web shop or from a till.

A refund counts on the trading day on which it is given, whatever the day of the sale was.

## When a branch changes its start time

A branch that opens longer at night gets a later start time. `day_starts` lists each start time with the date `from`
which it holds: the trading day of that date is the first one that starts at the new time. The trading day before it
started at the old time and ends, as every day does, when the next one starts.

## Before the opening

A branch has no trading day before the date in `opened`.
