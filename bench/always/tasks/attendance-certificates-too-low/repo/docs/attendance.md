# Attendance and certificates

Teachers enter only what is out of the ordinary, in `data/register/COURSE.csv`, with the number that the lesson has on the
list in the classroom:

| Entry | Meaning |
| :-- | :-- |
| `absent` | Wasn't there. |
| `late 20` | Missed 20 minutes of the lesson, at its start or its end. |
| `excused` | Wasn't there and brought a doctor's note. |

Whoever has no entry for a lesson was there from the start to the end.

## What counts

- The lessons that were held count, and cancelled ones don't. An entry for a lesson that wasn't held means nothing.
- Whoever joined a course later has a `from_lesson` in `participants.csv`. For them, the lessons from that number on count.
- An `excused` lesson doesn't count for the participant, neither as attended nor as missed.
- `late` takes the minutes off. Whoever misses more than half of a lesson has missed all of it.

The attendance is the minutes attended out of the minutes that count, as a whole percentage, rounded down.

## The certificate

`certificate PARTICIPANT` prints it from 80% on. It names the days of the first and the last lesson of the course that
were held, and the attended units of 45 minutes out of those that count, both rounded down to whole units.

`attendance COURSE` prints the percentages of a whole course, with the number of lessons that each participant missed
completely.
