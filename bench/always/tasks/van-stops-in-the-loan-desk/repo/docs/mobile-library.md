# The mobile library

From January 2027 a van brings the library to the villages. It stops at a dozen places, at some every week and at others
every second or third. This page says how the loan desk deals with that. What it doesn't mention stays as it is for the
branches.

## 1. Stops

1.1. A stop has a code of three capital letters, like a branch, and a name. No two places have the same code.

1.2. `lend`, `return`, `hold` and `holds` take the code of a stop wherever they take that of a branch. No copy belongs to a
stop, and a stop has no closing days of its own: `add-copy` and `close --branch` refuse one.

1.3. `import-stops FILE` reads the timetable, a CSV file with a head line and these columns:

    stop,name,first_visit,every_weeks,arrives,leaves
    WIL,Willowmere Green,2027-01-12,2,10:00,10:40
    FER,"Fernacre, chapel",2027-01-12,1,11:15,12:00

It prints `2 stops added`. A line is wrong if its code isn't three capital letters or is taken, if `first_visit` is no day,
if `every_weeks` isn't a whole number from 1 to 8, or if the times aren't written as above or the van would leave before it
arrives. If one line is wrong, the whole file is refused.

## 2. Visits

2.1. The van comes to a stop on its first visit and then every so many weeks, on the same day of the week.

2.2. The van doesn't drive on a closing day of all branches, that is, on a day entered with `close DAY REASON` and without
`--branch`. A visit planned for such a day doesn't take place, and the visits after it stay where they are. When single
branches are closed, by the day of the week or by a closing day of their own, doesn't matter to the van.

2.3. `cancel-visit STOP DAY` takes out the visit planned for DAY, for good. `move-visit STOP DAY NEW_DAY` puts it on another
day. All other visits stay where they are. Both also take a visit that doesn't take place because DAY is a closing day: that
is how the village gets one in its place. DAY is always the day for which the visit is planned at present, so a visit that was
moved can be moved again or cancelled. They refuse a DAY without a planned visit. `move-visit` also refuses a NEW_DAY that is
a closing day of all branches, or for which another visit to the stop is planned.

2.4. `visits STOP --from DAY` prints the next six visits that take place on DAY or later, one line each, such as
`2027-01-12  10:00-10:40`. With `--count N` it prints N of them.

## 3. Loans at a stop

3.1. At a stop a copy is lent or taken back only on a day on which the van is there. There is no letterbox.

3.2. A loan from a stop is due when the van is there: on the first visit on or after the day on which it ends. The day on
which it ends is counted as for a branch, and so is a renewal.

3.3. If the visit on which loans are due doesn't take place after all, or is moved to another day, earlier or later, then
those of them that aren't back are due on the first visit after the old day. A visit that was moved counts on its new day.
It makes no difference whether the visit was cancelled, moved, or fell on a closing day entered late. Other loans stay as
they are.

3.4. `cancel-visit` prints `WIL not visited on 2027-01-26, 3 loans moved`, and `move-visit` prints `WIL visited on 2027-01-28
instead of 2027-01-26, 3 loans moved`, on one line. The number that `close` prints counts the loans from stops too.

## 4. Holds to pick up at a stop

4.1. A copy that is ready for a stop travels in the van until the reader has had two chances: it is kept until the second
visit after the day on which the hold became ready. A visit on that same day doesn't count.

4.2. When the visits of a stop change, the day until which its ready holds are kept is worked out again by the same rule, from
the day on which each became ready. It can come out later or earlier.

## 5. Letters

5.1. For a loan from a stop the letters wait for the van. The first goes out on the day after the first visit that follows the
day on which the loan was due, and the last on the day after the third. Only visits that take place count, as things stand
when `letters` runs.

## 6. The van's sheet

6.1. `van DAY` prints what the driver needs on that day. For each stop, in the order in which the van arrives, there is a line
with the times, the code and the name, and below it, each with two spaces before it:

- what to hand out: the holds that are ready for this stop since an earlier day and are kept until DAY or longer, by barcode,
- what should come back: the loans from this stop that aren't back and are due on DAY or were due before, by the day and then
  the barcode.

    10:00-10:40  WIL  Willowmere Green
      hand out  T1007  R14  Jonna Petterdale
      due back  T1003  R12  Ivo Crannage  due 2027-01-12
    11:15-12:00  FER  Fernacre, chapel

6.2. On a day without visits it prints `no visits on 2027-01-13`.

## 7. The numbers of the year

7.1. `year` shows the loans from all stops together, in a line `Mobile library  412` after the branches. It is there from the
first stop on, also if the number is 0. `branches` and `stock` don't show the stops.
