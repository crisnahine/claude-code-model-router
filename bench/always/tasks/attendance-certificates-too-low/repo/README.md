# Termbook

Courses, lessons and attendance of the Tarnholt School of Languages, which has rooms in two buildings, Mill Street and
Quay House. The office works with it all day, and the pages at the doors and the teachers' pay come out of it too.

Python 3.9 or later and the standard library alone.

    python3 -m termbook lessons FR-B1-07        # the lessons of a course
    python3 -m termbook attendance FR-B1-07     # who attended how much of it
    python3 -m termbook certificate P112        # the certificate of attendance, or why there is none
    python3 -m termbook --data copy rooms 2026-11-02

`data/` holds the autumn term of 2026 as it stood on 18 December, after the last lesson.

| Where | What |
| :-- | :-- |
| `termbook/store.py` | Reads the files in `data/` |
| `termbook/closures.py`, `ranges.py` | The days on which a building is closed |
| `termbook/plan.py` | The lessons of a course |
| `termbook/attendance.py`, `certificates.py` | Who attended what |
| `termbook/pay.py`, `sheets.py`, `house.py`, `ics.py` | The other pages |
| `docs/` | The rules, one page for each part. Start with [timetable.md](docs/timetable.md) |

Tests: `python3 -m unittest discover -s tests -t .`
