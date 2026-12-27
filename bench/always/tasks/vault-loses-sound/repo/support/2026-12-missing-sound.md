# Missing sound, November and December 2026

Collected by Ottilie, archive desk. The newest is at the bottom.

## 17 November: the evensong

The night run wrote to archive@:

    evensong-1998-03-08 lacks chunk 843ffa07e75d
    harbour-lights-1102 lacks chunk 843ffa07e75d

`export` stops on both with `chunk 843ffa07e75d is missing`. The night before, `check` said that every recording was whole.

Nobody has touched the evensong since it was taken in in March, and it was exported for the anniversary programme in September.
The other one is Bram's programme about the station in the nineties. He was done with it on 3 November and it went on air on the 8th
without a fault. These are the lines about the two in the journal of the archive's vault:

    2026-03-09 take evensong-1998-03-08 /in/reel-2210-a.raw
    2026-11-02 take harbour-lights-1102 /in/hl-1102-studio.raw
    2026-11-02 trim harbour-lights-1102 --from 0 --to 1740.13
    2026-11-03 cut harbour-lights-1102 --from 1370.84 --to 1375.93
    2026-11-03 cut harbour-lights-1102 --from 278.24 --to 332.87
    2026-11-03 trim harbour-lights-1102 --from 0 --to 1552.94

The sweep of the 17th said `swept 16 chunks, 1,133,320 bytes`.

We got the evensong back from the reel, which took an afternoon. `take` said nothing, and `export` worked after that.

## 24 November: two more

`market-day-1987-06` and `quiz-0918`, a different chunk each, again after the sweep. Both are untouched since the summer. Bram thinks
that `sweep` is wrong about the days and deletes too early. I have set it to run once a week for now. That doesn't mend anything, it
only comes later.

Jorrit thinks that it's the backup, since it removes files too. But the backup copies *from* the vault, and I can't find a way
in which it could write to it.

## 2 December: the cutting room

Perhaps this has nothing to do with it. The cutting room withdrew everything on 5 November, all 587 recordings, to begin the winter
with an empty vault. `list` prints nothing any more. After the sweep of 23 November there are still 61 files in `chunks/`, and the
last line of `usage` is

    held by nobody  0 bytes

So those will stay for ever.

## 9 December: where we are

Eleven recordings in the archive's vault lack a chunk today. I have a list, and we will take them in again from the tapes one by one.
Two of them were edited in the last months, nine weren't. Sweeping is off in all three vaults until somebody has found this. The archive's
disk is full in about three weeks.
