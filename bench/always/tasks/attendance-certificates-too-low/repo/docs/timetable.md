# The lessons of a course

A course has a fixed number of lessons and one or more weekdays on which it meets. The office plans it once, on the day
that `planned_on` gives, and prints the list of its lessons. That list hangs in the classroom until the course is over,
and everybody goes by its numbers: teachers when they enter who was absent, the office when it moves a lesson.

## Planning

Planning goes from `first_day` on through the days on which the course meets. A day on which the building is closed, by a
closure that was announced on the day of the planning or before it, has no lesson and takes no number. Every other day
gets the next number, until the course has all its lessons. Two lessons on one day are numbered by their time.

## After the planning

A lesson keeps its number, whatever happens later.

- A closure that is announced after the day of the planning **cancels** the lessons on its days. They stay in the list as
  cancelled. The course doesn't get longer by them, and no other lesson changes.
- `changes.csv` has what the office changes: `moved` puts a lesson on another day, and at another time if one is given;
  `teacher` gives it to somebody else; `off` cancels it, when a teacher is ill for instance.
- A lesson that was moved belongs to its new day only. A closure of the old day doesn't concern it any more. If the
  building is closed on the new day, the lesson is cancelled, whenever that closure was announced.
- A lesson that is `off` stays off. A closure of its day changes nothing about it.

Which closure counts on a day is in [closures.md](closures.md).

## What prints it

`lessons COURSE` prints the list, with the reason for each lesson that fell to a closure. `calendar COURSE` gives the same
lessons as a calendar file. Phones know a lesson by its number, so a number that changes there makes a mess.
