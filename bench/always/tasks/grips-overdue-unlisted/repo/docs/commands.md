# Commands

All of them take `--book DIR` before the name of the command. Those that answer a question take `--on DAY` and answer for the
end of that day; without it they answer for all that is in the book.

An answer for a day is what was true on that day, as we know it now. What was entered or voided later counts like all the rest.

## due

The parts on a lift that are due for their test, or will be within 50 hours of running (`--within`). Failed ones come first,
by their number. The others follow, the one with the least hours left first, and by their number when it is the same.

```
G-031  grip    Lake Gondola   failed its test on 2026-12-03
G-052  grip    North Chair    547:10 h since the test, 47:10 h over
S-203  sheave  Lake Gondola   961:00 h since the test, 39:00 h left
```

Parts in the store aren't listed. A part that was never tested counts from its first hour. `data/kinds.json` says after how
many hours each kind of part is due.

## card

Everything in the journal about one part, in the order in which it happened, and where it stands. An entry that was entered on
another day than the one on which it happened has that day behind it.

```
2026-08-03 09:40  fitted on North Chair (entered 2026-08-17)
2026-10-06 13:20  tested, pass
G-052 is on North Chair, 96:05 h since the test, 504:40 h in all
```

## hours

How long each lift has run, in the order of `data/lifts.json`.

## enter

```
enter run LIFT HOURS        a run of a lift, such as 8:15
enter fitted PART LIFT      a part was put on a lift
enter removed PART          a part went to the store
enter tested PART RESULT    pass or fail
enter void NUMBER           the entry with that number was a mistake
```

`--at` is when it happened, and now if it isn't there; `--by` is who says so. It prints the number of the new entry.

## close-month

`close-month 2026-12` writes the snapshot of that month ([snapshots.md](snapshots.md)).
