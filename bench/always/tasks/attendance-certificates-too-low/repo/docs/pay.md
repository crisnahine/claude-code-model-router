# Pay

`pay TEACHER MONTH` prints the lessons for which we pay a teacher, by day, and their hours.

- A lesson that was held is paid to the teacher who gave it, also when somebody else gives the course.
- A lesson that fell to a closure is paid in full when the closure was announced less than 7 days before the day of the
  lesson. The list says `short notice` there. With 7 days or more it isn't paid.
- A lesson that is `off` isn't paid.

A lesson belongs to the month of the day on which it was held, or on which it would have been.
