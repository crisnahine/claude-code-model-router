# Closures

`data/closures.csv` has the times in which a building is closed, one line for each closure: its first and last day, which
both belong to it, the building or `all` for both, the day on which it was announced, and the reason. School holidays are
announced long before, a burst pipe on the same day.

## Which closure counts

Closures can follow each other or overlap. A building is closed on a day when at least one closure covers that day. If
one does, it is the one that counts for this day. If several do, the one that was announced first counts. No two closures
of a building are announced on the same day.

The closure that counts for a day decides whether the day was known to be closed when a course was planned
([timetable.md](timetable.md)) and whether a teacher is paid ([pay.md](pay.md)). It also gives the reason that is
printed for a lesson or for a day.

## The notice at the door

`notice BUILDING SINCE` prints what hangs at the door. People there want to know when they can come again, so closures
that overlap or follow each other without an open day between them are one line, from the first closed day to the last. It
has the reasons in the order of the first days of the closures, each reason once. What was over before `SINCE` is left
out.

`openings BUILDING FIRST LAST` prints the open days between the closures, each run with its number of days.
