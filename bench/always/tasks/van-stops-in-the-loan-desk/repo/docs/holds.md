# Holds

1. A reader can place a hold on any copy and says at which branch to pick it up. The reader who has the copy can't.
2. A hold is `waiting` until the copy is in. The hold that was placed first gets it: it is then `ready`, from the day on which
   the copy came back. If the copy is in when the hold is placed, it is ready on that day.
3. The copy is kept at the pickup branch until the seventh day on which that branch is open, not counting the day on which
   the hold became ready.
4. While a hold is ready, the copy is lent to nobody but its reader. When they take it, at whatever branch, the hold is
   `collected`.
5. In the night after the last day the hold is `lapsed`, and the next one that waits for the copy is ready from that night
   on. `nightly DAY` does this. It runs early in the morning of DAY, so a hold that is kept until the 14th lapses with
   `nightly` of the 15th.
