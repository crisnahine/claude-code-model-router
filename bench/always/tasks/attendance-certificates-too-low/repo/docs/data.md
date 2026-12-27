# The files in data/

| File | What is in it |
| :-- | :-- |
| `school.json` | The name of the school, its buildings, and the courses: building, room, teacher, `planned_on`, `first_day`, the number of `lessons`, and the `slots` in which it meets |
| `closures.csv` | [closures.md](closures.md) |
| `changes.csv` | Single lessons that the office changed, [timetable.md](timetable.md). `day` and `start` are for `moved`, `teacher` is for `teacher`. A lesson can have several lines, and they are done from top to bottom |
| `participants.csv` | Who is in which course. `from_lesson` is empty for whoever was there from the start |
| `register/COURSE.csv` | [attendance.md](attendance.md). A participant has at most one entry for a lesson |

Files are UTF-8 with commas. The office keeps them in a spreadsheet, and exports them every evening.
